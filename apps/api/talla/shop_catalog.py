"""Match existing imported variants. Shopify reads only, Firestore writes."""
import argparse
import hashlib
import json
import os
import re
import csv
from pathlib import Path
from datetime import UTC, datetime
from functools import lru_cache

from fastapi import HTTPException
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore

from . import identity
from .shopify import Shopify, require, fils
from .studio import cat, snapshot


@lru_cache
def database() -> firestore.Client:
    if identity.production():
        return firestore.Client(project=identity.project_id())
    host = os.environ.setdefault("FIRESTORE_EMULATOR_HOST","127.0.0.1:8086")
    require(host=="127.0.0.1:8086","Local Firestore only.",503)
    return firestore.Client(project="demo-talla",credentials=AnonymousCredentials())


def digest(data: object) -> str:
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def sizes(product: dict) -> list[str]:
    # Imported test stock is independent of observed retailer availability.
    return list(dict.fromkeys(v["size"] for v in product["variants"])) or ["Sandbox - Unspecified"]


def variants(p: dict) -> list[dict]:
    color=p["attributes"]["primary_color"]
    ref=p["product_id"]
    return [dict(product=ref,key=ref+"-"+re.sub("[^A-Z0-9]+","-",size.upper()).strip("-"),
                 size=size,color=color,sandboxSize=not bool(p["variants"]),
                 price=cat.price(p),currency="AED") for size in sizes(p)]


def mapping_ref(domain: str, ref: str):
    return database().collection("shopifyStores").document(domain).collection("products").document(ref)


def expected(catalog: dict, source: Path | None=None) -> dict:
    plan={v["key"]:v for p in catalog.values() for v in variants(p)}
    if source:
        with source.open(encoding="utf-8-sig",newline="") as csv_file:
            rows=list(csv.DictReader(csv_file))
        require(len(rows)==len(plan) and {r["SKU"] for r in rows}==set(plan),"CSV SKU mismatch.")
        for row in rows:
            v=plan[row["SKU"]]
            require(row["URL handle"]==v["product"].lower() and row["Option1 value"]==v["size"]
                    and row["Option2 value"]==v["color"] and fils(row["Price"])==v["price"]
                    and row["Fulfillment service"]=="manual", "CSV mismatch for "+v["key"])
    return plan


QUERY="""query($loc:ID!,$after:String){
  productVariants(first:50,query:"sku:TALLA-*",after:$after){
    pageInfo{hasNextPage endCursor}
    nodes{id sku price inventoryPolicy selectedOptions{name value}
      product{id handle status tags}
      inventoryItem{tracked requiresShipping inventoryLevel(locationId:$loc){
        quantities(names:["available"]){quantity}}}
    }
  }
}"""


def sync(shop: Shopify, catalog: dict, plan: dict) -> int:
    store=shop.verify()
    print("Approved AED development store and active manual location verified.",flush=True)
    shop.permissions()
    print("Required access scopes verified.",flush=True)
    found: dict[str,list]={}
    cursor=None
    while True:
        page=shop.graphql(QUERY,loc=shop.location,after=cursor)["productVariants"]
        for row in page["nodes"]:
            sku=row["sku"] or ""
            if sku.startswith("TALLA-"):
                found.setdefault(sku,[]).append(row)
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor=page["pageInfo"]["endCursor"]
        require(cursor,"Incomplete Shopify pagination.")
    missing=[]
    mapped={}
    for sku,v in plan.items():
        options=found.get(sku,[])
        if len(options)!=1:
            missing.append((sku,"missing" if not options else "duplicate SKU"))
            continue
        row=options[0]
        try:
            inventory=shop.validate_variant(row,v)
            require(fils(row["price"])==v["price"],"price mismatch")
            product=row["product"]["id"]
            mapped.setdefault(v["product"],[]).append(dict(**v,sku=sku,inventory=inventory,
                        gid=row["id"],productGid=product,requiresShipping=row["inventoryItem"]["requiresShipping"]))
        except HTTPException as e:
            missing.append((sku,e.detail))
    extra=sorted(set(found)-set(plan))
    print("Unmatched:",missing,"Extra SKUs:",extra,flush=True)
    require(mapped,"No verified matches. Check store, scopes and imported SKUs.")
    if identity.production():
        require(not missing and not extra, "No hosted writes until every SKU matches.")
    batch=database().batch()
    for ref,p in catalog.items():
        rows=mapped.get(ref,[])
        doc=mapping_ref(shop.domain,ref)
        if not rows:
            batch.delete(doc)
            continue
        require(len({r["productGid"] for r in rows})==1,"Conflicting product mapping.")
        batch.set(doc,dict(id=rows[0]["productGid"],store=store,location=shop.location,version=digest(p),
                     synced=datetime.now(UTC).isoformat(),variants=rows))
    batch.commit(retry=None,timeout=12)
    qty=[r["inventory"] for rows in mapped.values() for r in rows]
    print(f"Mapped {len(mapped)} products and {len(qty)} variants. Stock range {min(qty)} to {max(qty)}.")
    return int(bool(missing or extra))


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map",action="store_true",help="Read Shopify and refresh local GID mappings")
    parser.add_argument("--startup",action="store_true",help="Refresh only if sandbox integration is explicitly enabled")
    parser.add_argument("--csv",type=Path,help="Check the original import file locally")
    args=parser.parse_args()
    try:
        catalog=snapshot()
        plan=expected(catalog,args.csv)
        print(f"Validated {len(catalog)} products, {len(plan)} sandbox variants.",flush=True)
        shop=Shopify()
        if args.startup and identity.production():
            raise SystemExit("Local startup sync is disabled in production")
        if args.map or (args.startup and shop.enabled):
            raise SystemExit(sync(shop,catalog,plan))
    except HTTPException as exc:
        raise SystemExit(exc.detail) from None


if __name__=="__main__":
    main()
