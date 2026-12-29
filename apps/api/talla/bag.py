"""Validated selections, Firestore compare-and-set and exact quote construction."""
import time
from copy import deepcopy
from uuid import uuid4
from typing import Literal

from fastapi import HTTPException
from google.api_core.exceptions import GoogleAPICallError
from pydantic import BaseModel, ConfigDict, Field

from .shop_catalog import database, mapping_ref, digest, variants, sizes
from .shopify import Shopify, require
from .studio import cat, snapshot

PENDING = {"submitting","draft","unknown"}


class Action(BaseModel):
    model_config = ConfigDict(strict=True,extra="forbid")
    action: Literal["get","add","remove","update","clear","replace","quote"]
    items: list[str] = Field(default_factory=list,max_length=10)
    exclude: list[str] = Field(default_factory=list,max_length=10)
    owned: list[str] = Field(default_factory=list,max_length=10)
    size: str | None = Field(default=None,min_length=1,max_length=32)
    quantity: int | None = Field(default=None,ge=1,le=10)
    preview: bool = False
    cheaper: bool = False


class Change(Action):
    bagId: str
    revision: int
    outfitId: str
    version: int


def empty(uid: str) -> dict:
    return dict(id=uuid4().hex,uid=uid,sessionId="",revision=0,lines=[],currency="AED",
                status="open",mode="sandbox",subtotal=0,quote=None,receipt=None,
                updated=int(time.time()),events=[],seen={},sizes={},owned=[])


def event(b: dict, name: str) -> None:
    b["events"] = (b["events"]+[dict(name=name,at=int(time.time()))])[-24:]


class Record:
    def __init__(self, uid: str):
        self.uid = uid
        self.ref = database().collection("tallaShopping").document(digest(uid))
        snap = self.ref.get(timeout=4,retry=None)
        self.stamp = snap.update_time
        self.bag = snap.to_dict()["state"] if snap.exists else empty(uid)
        require(self.bag["uid"]==uid,"Bag unavailable.",404)
        if not snap.exists:
            try:
                self.save()
            except HTTPException:
                # Concurrent initial reads may have created the same user's empty bag.
                snap=self.ref.get(timeout=4,retry=None)
                if not snap.exists:
                    raise
                self.stamp=snap.update_time
                self.bag=snap.to_dict()["state"]
                require(self.bag["uid"]==uid,"Bag unavailable.",404)

    def save(self) -> None:
        self.bag["updated"] = int(time.time())
        value = {"state":self.bag}
        try:
            if self.stamp is None:
                result = self.ref.create(value,timeout=4,retry=None)
            else:
                result = self.ref.update(value,option=database().write_option(last_update_time=self.stamp),
                                         timeout=4,retry=None)
            self.stamp = result.update_time
        except GoogleAPICallError:
            raise HTTPException(409,"Bag changed or storage unavailable. Refresh the bag.") from None

    def receipt(self, key: str) -> dict | None:
        doc = self.ref.collection("orders").document(key).get(timeout=4,retry=None).to_dict()
        if doc:
            require(doc["uid"]==self.uid,"Receipt unavailable.",404)
            return doc["receipt"]
        return None

    def archive(self) -> None:
        b = self.bag
        self.ref.collection("orders").document(b["quote"]["id"]).set(
            dict(uid=self.uid,quote=b["quote"],receipt=b["receipt"],draft=b["draft"]),retry=None,timeout=4)


def look_data(current: dict) -> tuple[dict, list[str], cat.Request]:
    require(current and current.get("outfits"),"Request a current outfit first.")
    pool = snapshot()
    q = cat.Request(prompt="Current outfit",**current["constraints"])
    look = next(o for o in current["outfits"] if o["rank"]==current.get("rank",1))
    ids = [p["product_id"] for p in look["items"]]
    try:
        total = cat.validate(pool,q,cat.Choice(ids=ids,reason="shopping"))
    except ValueError:
        raise HTTPException(409,"Outfit no longer valid. Request a new look.") from None
    require(total==look["total_minor"] and all(i["price_minor"]==cat.price(pool[i["product_id"]])
            for i in look["items"]),"Catalog changed. Request a new look.")
    return pool,ids,q


def resolve(keys: list[str], ids: list[str], pool: dict) -> list[str]:
    selected = []
    for key in keys:
        matches = [ref for ref in ids if key in (ref,pool[ref]["category"],cat.group(pool[ref]))]
        require(len(matches)==1 and matches[0] not in selected,
                "Which piece do you mean? Please specify its garment type.",422)
        selected.append(matches[0])
    return selected


def line(p: dict, size: str | None, qty: int, session: str, current: dict, q: cat.Request) -> dict:
    selected=next(o for o in current["outfits"] if o["rank"]==current.get("rank",1))
    options = sizes(p)
    require(options,"No eligible sandbox sizes.")
    if not size and len(options)==1:
        size=options[0]
    if size:
        size = next((s for s in options if s.casefold()==size.casefold()),None)
        require(size,"Select an available size for "+p["name"]+": "+", ".join(options),422)
    v = next((v for v in variants(p) if v["size"]==size),None)
    now = int(time.time())
    return dict(product=p["product_id"],category=p["category"],name=p["name"],retailer=p["retailer"],
                size=size,options=options,key=v["key"] if v else None,sandboxSize=not bool(p["variants"]),
                color=p["attributes"]["primary_color"],quantity=qty,price=cat.price(p),subtotal=cat.price(p)*qty,
                sourceProducts=[i["product_id"] for i in selected["items"]],
                source=current["outfitId"],version=current["version"],session=session,
                budget=q.budget,inclusive=q.inclusive,catalog=digest(p),created=now,updated=now,
                gid=None,productGid=None,availability="unchecked" if v else "size required")


def mapped(shop: Shopify, p: dict, item: dict, store: str | None=None) -> dict | None:
    if not item["key"] or not shop.enabled:
        return None
    shop.configured()
    data = mapping_ref(shop.domain,item["product"]).get(timeout=4,retry=None).to_dict()
    if not data or data["version"]!=digest(p) or data["location"]!=shop.location or (store and data["store"]!=store):
        return None
    return next((v for v in data["variants"] if v["key"]==item["key"] and
                v["productGid"]==data["id"] and all(v[k]==item[k] for k in ("product","color","size"))),None)


def binding(sid: str, current: dict) -> dict:
    return dict(sessionId=sid,outfitId=current["outfitId"],version=current["version"])


def validate_change(b: dict, cmd: Change, current: dict) -> None:
    require(b["status"] not in PENDING and b["status"]!="completed","Resolve this order or start a new bag.")
    require(b["id"]==cmd.bagId and b["revision"]==cmd.revision,"Bag changed. Refresh first.")
    require(current and cmd.outfitId==current["outfitId"] and cmd.version==current["version"],
            "Outfit changed. Review the current look.")


def modify(b: dict, cmd: Change, sid: str, current: dict, shop: Shopify, preview_ok: bool,
           replacement: str | None=None) -> None:
    validate_change(b,cmd,current)
    pool,ids,q = look_data(current)
    lines = {i["product"]:i for i in b["lines"]}
    if sid!=b["sessionId"]:
        b["sizes"],b["owned"]={},[]
    if cmd.preview:
        require(preview_ok,"No completed preview for this look. Which outfit do you mean?")
    if cmd.action=="clear":
        lines.clear()
    elif cmd.action=="add":
        locked={cat.slot(c) for c in q.owned}
        lines={ref:i for ref,i in lines.items() if cat.slot(i["category"]) not in locked}
        owned=resolve(cmd.owned,ids,pool)
        b["owned"]=sorted(set(b["owned"]+owned))
        exclude = resolve(cmd.exclude,ids,pool)+owned
        for ref in owned:
            lines.pop(ref,None)
        selected = resolve(cmd.items,ids,pool) if cmd.items else ids
        selected = [i for i in selected if i not in exclude and i not in b["owned"]]
        require(selected and (not cmd.size or len(selected)==1),"Specify which garment and size.",422)
        for ref in selected:
            if ref in lines:
                continue
            p = pool[ref]
            confirmed = cmd.size or b["sizes"].get(p["category"]) or q.sizes.get(p["category"]) or q.sizes.get(cat.group(p))
            if confirmed not in sizes(p) and not cmd.size:
                confirmed=None
            lines[ref] = line(p,confirmed,cmd.quantity or 1,sid,current,q)
            if cmd.size:
                b["sizes"][p["category"]]=lines[ref]["size"]
    elif cmd.action in ("remove","update","replace"):
        targets = resolve(cmd.items,list(lines),pool)
        require(len(targets)==1,"Which bag item?",422)
        ref=targets[0]
        old=lines[ref]
        if cmd.action!="update":
            del lines[ref]
        if cmd.action=="replace":
            require(replacement and replacement in ids and replacement not in lines and replacement!=ref
                    and cat.group(pool[replacement])==cat.group(pool[ref]),"Select a valid alternative.")
            p = pool[replacement]
            lines[replacement]=line(p,old["size"] if old["size"] in sizes(p) else None,
                                    old["quantity"],sid,current,q)
        if cmd.action=="update":
            require(cmd.quantity or cmd.size,"Provide a quantity or size.",422)
            require(old["catalog"]==digest(pool[ref]),"Remove this changed product and add it again.")
            updated=line(pool[ref],cmd.size or old["size"],cmd.quantity or old["quantity"],sid,current,q)
            for k in ("created","source","sourceProducts","version","session","budget","inclusive"):
                updated[k]=old[k]
            if cmd.size:
                b["sizes"][pool[ref]["category"]]=updated["size"]
            lines[ref]=updated
    else:
        raise HTTPException(422,"Invalid shopping change.")
    event(b,"Products resolved")
    for i in lines.values():
        if i["key"] and not i["gid"] and shop.enabled:
            v=mapped(shop,pool[i["product"]],i)
            require(v and v["price"]==i["price"],"This variant needs a catalogue refresh.")
            i.update(gid=v["gid"],productGid=v["productGid"])
        if not i["key"] and shop.enabled:
            p = pool[i["product"]]
            data = mapping_ref(shop.domain,i["product"]).get(timeout=4,retry=None).to_dict()
            require(data and data["version"]==digest(p) and data["location"]==shop.location,
                    "Size mappings unavailable for "+p["name"])
            options = {v["size"] for v in data["variants"] if v["productGid"]==data["id"]
                       and v["product"]==i["product"] and v["price"]==i["price"] and v["color"]==i["color"]}
            require(set(i["options"]) <= options, "Some size options are not mapped.")
        if i["key"]:
            i["availability"]="unchecked" if i["gid"] else "not synced"
    b.update(lines=list(lines.values()),subtotal=sum(i["subtotal"] for i in lines.values()),
             revision=b["revision"]+1,quote=None,status="open",error=None,**binding(sid,current))
    event(b,"Bag updated")


def budget_ok(total: int, lines: list, q: cat.Request) -> bool:
    return cat.within(total,q) and all(i["budget"] is None or (total <= i["budget"] if i["inclusive"] else total < i["budget"]) for i in lines)


def evaluate(b: dict, current: dict, shop: Shopify) -> dict:
    pool,_,q=look_data(current)
    lines=deepcopy(b["lines"])
    require(lines and len(lines)==len({i["product"] for i in lines}),"Choose unique bag items.")
    require(not set(b["owned"]).intersection(i["product"] for i in lines),"Exclude owned items first.")
    require(all(i["size"] for i in lines),"Choose a size for each item first.",422)
    require(budget_ok(b["subtotal"],lines,q),"The bag exceeds the styling budget.")
    locked={cat.slot(c) for c in q.owned}
    require(not any(cat.slot(i["category"]) in locked for i in lines),
            "Remove previously added garments that are now locked as owned.")
    store=shop.verify()
    for i in lines:
        p=pool.get(i["product"])
        require(p and i["product"] in i["sourceProducts"] and digest(p)==i["catalog"] and 1<=i["quantity"]<=10 and cat.price(p)==i["price"]
                and i["subtotal"]==i["quantity"]*i["price"] and i["key"] in
                [v["key"] for v in variants(p) if v["size"]==i["size"]],"Bag item changed. Remove and re-add it.")
        v=mapped(shop,p,i,store)
        require(v,"Missing sandbox mapping for "+i["name"]+". Synchronize the catalog.")
        i.update(gid=v["gid"],productGid=v["productGid"],availability="checked",catalogPrice=i["price"])
    require(len({i["gid"] for i in lines})==len(lines),"Duplicate Shopify variant.")
    event(b,"Variants validated")
    shop.check(lines,reprice=True)
    event(b,"Sandbox inventory checked")
    costs=shop.calculate(lines)
    require(budget_ok(costs["total"],lines,q),"Total exceeds the styling budget.")
    return dict(lines=lines,store=store,domain=shop.domain,location=shop.location,costs=costs,
                currency="AED",mode="sandbox",budget=q.budget,inclusive=q.inclusive,
                uid=b["uid"],bagId=b["id"],revision=b["revision"],**binding(b["sessionId"],current))


def prepare(b: dict, sid: str, current: dict, shop: Shopify) -> None:
    b.update(**binding(sid,current))
    bound=evaluate(b,current,shop)
    now=int(time.time())
    quote=dict(**bound,id="talla-"+uuid4().hex,created=now,expires=now+300)
    for original,priced in zip(b["lines"],bound["lines"]):
        original.update(gid=priced["gid"],productGid=priced["productGid"],availability="checked")
    quote["bagDigest"]=digest(b["lines"])
    quote["digest"]=digest(quote)
    b.update(quote=quote,status="quoted",error=None)
    event(b,"Quote prepared")
    event(b,"Awaiting your confirmation")
