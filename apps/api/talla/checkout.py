"""Confirmation and reconciliation are intentionally outside the agent surface."""
import time
from typing import Callable, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .bag import PENDING, Record, evaluate, event
from .shop_catalog import digest
from .shopify import Shopify, TAG, Rejected, charges, money, require, validate_lines


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    quoteId: str = Field(pattern=r"^talla-[0-9a-f]{32}$")
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    mode: Literal["sandbox"]


def authorize(b: dict, uid: str, cmd: Confirmation, sid: str, current: dict) -> dict:
    q=b.get("quote")
    require(q and b["uid"]==uid==q["uid"] and q["id"]==cmd.quoteId,"Quote unavailable.",404)
    require(b["status"]=="quoted" and b["id"]==q["bagId"] and b["revision"]==q["revision"]
            and q["mode"]==cmd.mode=="sandbox" and q["currency"]=="AED" and digest(b["lines"])==q["bagDigest"]
            and sid==q["sessionId"] and current and q["version"]==current["version"]
            and q["outfitId"]==current["outfitId"] and time.time()<q["expires"]
            and q["digest"]==cmd.digest==digest({k:v for k,v in q.items() if k!="digest"}),
            "Quote expired or changed. Review your bag again.")
    return q


def receipt(record: Record, draft: dict) -> None:
    b=record.bag
    q=b["quote"]
    order=draft.get("order")
    require(order and draft["status"]=="COMPLETED" and draft["id"]==b["draft"] and
            order["id"].startswith("gid://shopify/Order/") and order["name"] and
            order["fullyPaid"] is False and order["displayFinancialStatus"]=="PENDING" and
            money(order["totalPriceSet"])==q["costs"]["total"],"Order needs verification in Shopify Admin.")
    validate_lines(order["lineItems"]["nodes"],q["lines"])
    event(b,"Shopify order completed")
    b["receipt"]=dict(reference=q["id"],shopifyId=order["id"],name=order["name"],at=order["createdAt"],
        payment=order["displayFinancialStatus"],currency="AED",mode="sandbox",costs=q["costs"],lines=q["lines"])
    record.archive()
    event(b,"Receipt generated")
    b.update(status="completed",error=None)
    record.save()


def uncertain(record: Record, exc: Exception) -> None:
    b=record.bag
    b.update(status="unknown",receipt=None,error=exc.detail if isinstance(exc,HTTPException)
             else "Order status unknown. Check Shopify before proceeding.")
    event(b,"Reconciliation required")
    record.save()


def confirm(record: Record, uid: str, sid: str, current: dict, cmd: Confirmation,
            shop: Shopify, active: Callable[[],bool]) -> None:
    b=record.bag
    q=authorize(b,uid,cmd,sid,current)
    try:
        bound=evaluate(b,current,shop)
        require(all(q[k]==v for k,v in bound.items()) and active(),"Quote changed. Review again for updated totals.")
        authorize(b,uid,cmd,sid,current)
    except Exception:
        b.update(quote=None,status="open")
        event(b,"Quote invalidated")
        record.save()
        raise
    b.update(status="submitting",approvedAt=int(time.time()),draft=None,error=None)
    event(b,"Confirmation received")
    record.save()  # CAS before any order write. Never replay a mutation after this point.
    try:
        def check() -> None:
            require(active() and time.time()<q["expires"],"Outfit or quote expired during submission.")
        check()
        draft=shop.create(q,check)
        b.update(status="draft",draft=draft["id"])
        event(b,"Shopify draft created")
        record.save()
        require({TAG,q["id"]}<=set(draft["tags"]) and draft["status"]=="OPEN"
                and charges(draft,q["lines"])==q["costs"],"Draft changed. Do not complete it.")
        shop.check(q["lines"])
        check()
        result=shop.complete(b["draft"],q["store"],check)
        receipt(record,result)
    except Rejected as exc:
        b.update(status="open",quote=None,error=exc.detail)
        event(b,"Draft rejected")
        record.save()
    except Exception as exc:
        uncertain(record,exc)


def reconcile(record: Record, shop: Shopify) -> None:
    b=record.bag
    if b["status"]=="completed":
        return
    require(b["status"] in PENDING and b["quote"]["domain"]==shop.domain,"No pending sandbox order.")
    require(b["status"]=="unknown" or time.time()-b["updated"]>120,"Submission still in progress.")
    draft=shop.reconcile(b["quote"],b["draft"])
    b["draft"]=draft["id"]
    if not draft.get("order"):
        uncertain(record,HTTPException(409,"Draft exists without a confirmed order. Inspect it in Shopify Admin."))
        return
    receipt(record,draft)
