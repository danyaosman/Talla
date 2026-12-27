"""Deterministic private sandbox variant plan and explicit development-store sync."""
import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from functools import lru_cache

from fastapi import HTTPException
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore

from .shopify import Shopify, TAG, require, fils
from .studio import cat, snapshot


@lru_cache
def database() -> firestore.Client:
    host = os.environ.setdefault("FIRESTORE_EMULATOR_HOST","127.0.0.1:8086")
    require(host=="127.0.0.1:8086","Local Firestore only.",503)
    return firestore.Client(project="demo-talla",credentials=AnonymousCredentials())


def digest(data: object) -> str:
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def sizes(product: dict) -> list[str]:
    if product["variants"]:
        return list(dict.fromkeys(cat.labels(product)))
    if product["category"]=="shoes":
        return list(map(str,range(36,42) if product["gender"]=="women" else range(39,46)))
    return ["One size"] if product["category"] in ("accessory","handbag","belt") else ["S","M","L","XL"]


def variants(p: dict) -> list[dict]:
    color = p["attributes"]["primary_color"]
    ref = p["product_id"]
    return [dict(product=ref,key=ref+"-"+digest([color,size])[:12],size=size,color=color,
                 sandboxSize=not bool(p["variants"]),price=cat.price(p),currency="AED") for size in sizes(p)]


def mapping_ref(domain: str, ref: str):
    return database().collection("shopifyStores").document(domain).collection("products").document(ref)


def product_input(p: dict, location: str, previous: dict | None) -> dict:
    rows = variants(p)
    ref = p["product_id"]
    require(rows and len(rows)<=100 and len({v["key"] for v in rows})==len(rows),"Check sizes for "+ref)
    options = [{"name":name,"values":[{"name":s} for s in dict.fromkeys(v[name.lower()] for v in rows)]}
               for name in ("Size","Color")]
    ids = {v["sku"]:v["id"] for v in previous["variants"]["nodes"]} if previous else {}
    require(set(ids)<=set(v["key"] for v in rows),"Unrecognized or removed SKU on "+ref+". Review before syncing.")
    inputs = []
    for v in rows:
        price = v["price"]
        variant = dict(price=f"{price//100}.{price%100:02}",sku=v["key"],taxable=False,
                       inventoryPolicy="DENY",inventoryItem=dict(tracked=True,requiresShipping=False),
                       inventoryQuantities=[dict(locationId=location,name="available",quantity=10)],
                       optionValues=[dict(optionName=n,name=v[n.lower()]) for n in ("Size","Color")])
        if v["key"] in ids:
            variant["id"] = ids[v["key"]]
        inputs.append(variant)
    return dict(title="[Talla sandbox] "+p["name"],handle=ref.lower(),tags=[TAG,ref],status="ACTIVE",
                vendor="Talla sandbox",productOptions=options,variants=inputs,
                metafields=[dict(namespace="talla",key=k,type="single_line_text_field",value=value)
                            for k,value in (("source",p["commerce"]["product_url"]),("retailer",p["retailer"]),
                                            ("product_id",ref))])


def sync_one(shop: Shopify, p: dict) -> dict:
    ref = p["product_id"]
    store = shop.verify()
    doc = mapping_ref(shop.domain,ref)
    saved = doc.get(timeout=4,retry=None).to_dict()
    lookup = {"id":saved["id"]} if saved else {"handle":ref.lower()}
    previous = shop.graphql("""query($key:ProductIdentifierInput!){productByIdentifier(identifier:$key){
       id tags variants(first:100){nodes{id sku}}}}""",key=lookup)["productByIdentifier"]
    require(not saved or (previous and saved["store"]==store),"Mapped product or store changed.")
    require(not previous or {TAG,ref}<=set(previous["tags"]),"Refusing to change unrelated product.")
    data = product_input(p,shop.location,previous)
    result = shop.graphql("""mutation($key:ProductSetIdentifiers!,$input:ProductSetInput!){
      productSet(identifier:$key,input:$input,synchronous:true){userErrors{field}
        product{id variants(first:100){nodes{id sku price inventoryQuantity}}}}}""",
      key=lookup,input=data)["productSet"]["product"]
    actual = {v["sku"]:v for v in result["variants"]["nodes"]}
    rows = variants(p)
    require(set(actual)=={v["key"] for v in rows},"Incomplete variant sync.")
    for v in rows:
        a = actual[v["key"]]
        require(fils(a["price"])==v["price"],"Incorrect price after sync.")
        v.update(gid=a["id"],productGid=result["id"],inventory=a["inventoryQuantity"],sku=v["key"])
    record = dict(id=result["id"],store=store,location=shop.location,version=digest(p),
                  synced=datetime.now(UTC).isoformat(),variants=rows)
    doc.set(record,retry=None,timeout=5)
    return dict(product=ref,id=result["id"],variants=len(rows),operation="updated" if previous else "created")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply",metavar="APPROVED.myshopify.com")
    args = parser.parse_args()
    shop = Shopify()
    data = snapshot()
    count = sum(len(product_input(p,"plan",None)["variants"]) for p in data.values())
    print(f"Validated {len(data)} products, {count} sandbox variants.")
    if not args.apply:
        return
    shop.configured()
    require(args.apply==shop.domain,"Store must match configured development store.")
    report = []
    for p in data.values():
        try:
            result = sync_one(shop,p)
        except Exception as e:
            result = dict(product=p["product_id"],error=e.detail if isinstance(e,HTTPException) else type(e).__name__)
        print(json.dumps(result),flush=True)
        report.append(result)
        if "error" in result:
            raise SystemExit("Stopped. Inspect the last product and mapping before manually resuming.")
    print("Synchronized",len(report),"products and",count,"variants.")


if __name__=="__main__":
    main()
