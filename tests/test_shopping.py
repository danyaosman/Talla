"""Offline shopping checks. No Shopify, Gemini or image dispatch."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier,Lock
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from talla import bag, checkout
from talla.shopify import Shopify,TAG,fils
from talla.shop_catalog import expected
from talla.studio import Profile,RecommendRequest,style


def look():
    current=asyncio.run(style(RecommendRequest(prompt="Men shirt trousers separates"),Profile()))
    current.update(outfitId="look",version=1)
    return current


def cmd(b, action="add",**kw):
    return bag.Change(action=action,bagId=b["id"],revision=b["revision"],outfitId="look",version=1,**kw)


class Fixture:
    enabled=False
    domain="fixture.myshopify.com"
    location="test"
    def verify(self):
        return "store"

    def check(self,lines,**kwargs):
        assert all(i["gid"] for i in lines)

    def calculate(self,lines):
        sub=sum(i["subtotal"] for i in lines)
        return dict(subtotal=sub,tax=0,included=False,shipping=0,total=sub)


@pytest.fixture
def prepared(monkeypatch):
    current=look()
    b=bag.empty("owner")
    provider=Fixture()
    bag.modify(b,cmd(b),"s",current,provider,False)
    for item in list(b["lines"]):
        bag.modify(b,cmd(b,"update",items=[item["product"]],size=item["options"][0]),"s",current,provider,False)
    monkeypatch.setattr(bag,"mapped",lambda shop,p,i,store:dict(gid=i["key"],productGid=i["product"]))
    bag.prepare(b,"s",current,provider)
    c=checkout.Confirmation(quoteId=b["quote"]["id"],digest=b["quote"]["digest"],mode="sandbox")
    return b,current,c,provider


def test_catalog_and_fils():
    assert fils("1.01")==101
    with pytest.raises(HTTPException):
        fils("0.001")
    plan=expected(bag.snapshot())
    assert len({v["product"] for v in plan.values()})==59 and len(plan)==245
    q=bag.cat.Request(prompt="test",gender="men",budget=50000,inclusive=False)
    assert not bag.budget_ok(50000,[],q) and bag.budget_ok(49999,[],q)
    q.inclusive=True
    assert bag.budget_ok(50000,[],q) and not bag.budget_ok(50001,[],q)


def test_invalid_inputs():
    b=bag.empty("owner")
    current=look()
    for options in (dict(items=["bad"]),dict(items=["shirt"],size="bogus"),dict(preview=True)):
        with pytest.raises(HTTPException):
            bag.modify(b,cmd(b,**options),"s",current,Fixture(),False)
    for options in (dict(quantity=-1),dict(quantity=True),dict(price=100),dict(action="confirm")):
        with pytest.raises(ValidationError):
            bag.Action.model_validate({"action":"add",**options})
    bag.modify(b,cmd(b,owned=["trousers"]),"s",current,Fixture(),False)
    assert all(i["category"]!="trousers" for i in b["lines"])


@pytest.mark.parametrize("case",["user","session","expiry","revision","amount","size","quantity","variant","outfit","digest"])
def test_invalid_approval(prepared,case):
    b,current,c,_=prepared
    uid,sid="owner","s"
    if case=="user": uid="stranger"
    if case=="session": sid="other"
    if case=="expiry": b["quote"]["expires"]=0
    if case=="revision": b["revision"]+=1
    if case=="amount": b["quote"]["costs"]["total"]+=1
    if case=="size": b["lines"][0]["size"]="unapproved"
    if case=="quantity": b["lines"][0]["quantity"]+=1
    if case=="variant": b["lines"][0]["gid"]="another"
    if case=="outfit": current["version"]+=1
    if case=="digest": c.digest="0"*64
    with pytest.raises(HTTPException):
        checkout.authorize(b,uid,c,sid,current)


def test_concurrent_submission_and_timeout(prepared):
    b,current,c,provider=prepared
    gate=Barrier(2)
    lock=Lock()
    reserved=[]
    calls=[]
    def dispatch(q,check):
        calls.append(q["id"])
        raise TimeoutError()
    provider.create=dispatch
    def submit():
        record=SimpleNamespace(bag=deepcopy(b))
        def save():
            if record.bag["status"]=="submitting":
                gate.wait(timeout=3)
                with lock:
                    if reserved:
                        raise HTTPException(409,"Conflict")
                    reserved.append(c.quoteId)
        record.save=save
        try:
            checkout.confirm(record,"owner","s",current,c,provider,lambda:True)
        except HTTPException:
            return "conflict"
        with pytest.raises(HTTPException):
            checkout.confirm(record,"owner","s",current,c,provider,lambda:True)
        return record.bag["status"]
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(lambda _:submit(),range(2)))==["conflict","unknown"]
    assert calls==[c.quoteId]


def test_reject_payment_and_live_store(monkeypatch):
    s=Shopify()
    monkeypatch.setattr(s,"graphql",lambda *a,**k:dict(shop=dict(myshopifyDomain=s.domain,
        plan=dict(partnerDevelopment=False),currencyCode="AED"),location=dict(isActive=True)))
    with pytest.raises(HTTPException):
        s.verify()
    monkeypatch.setenv("SHOPIFY_ALLOW_REAL_PAYMENTS","true")
    with pytest.raises(HTTPException):
        Shopify().configured()
    monkeypatch.setattr(s,"verify",lambda:"sandbox")
    def complete(query,**kw):
        assert "paymentPending:true" in query and "paymentGatewayId" not in query
        return {"draftOrderComplete":{"draftOrder":{}}}
    monkeypatch.setattr(s,"graphql",complete)
    s.complete("draft","sandbox",lambda:None)


def test_changed_stock(prepared):
    b,current,c,provider=prepared
    record=SimpleNamespace(bag=b,save=lambda:None)
    def unavailable(lines,**kwargs):
        raise HTTPException(409,"Insufficient inventory")
    provider.check=unavailable
    with pytest.raises(HTTPException):
        checkout.confirm(record,"owner","s",current,c,provider,lambda:True)
    assert b["status"]=="open" and b["quote"] is None and b["lines"]


def test_price_change_requires_new_quote(prepared):
    b,current,c,provider=prepared
    def change(lines,**kwargs):
        lines[0]["price"]+=1
        lines[0]["subtotal"]+=lines[0]["quantity"]
    provider.check=change
    with pytest.raises(HTTPException):
        checkout.confirm(SimpleNamespace(bag=b,save=lambda:None),"owner","s",current,c,provider,lambda:True)
    assert b["status"]=="open" and not b["quote"]


@pytest.mark.parametrize("outcome",["PENDING","PAID","timeout"])
def test_receipt_requires_matching_unpaid_order(prepared,outcome):
    b,current,c,provider=prepared
    archive=[]
    writes=[]
    record=SimpleNamespace(bag=b,save=lambda:writes.append(deepcopy(b)),archive=lambda:archive.append(b["receipt"]))
    def cash(n):
        return {"shopMoney":{"amount":f"{n//100}.{n%100:02}","currencyCode":"AED"}}
    lines={"nodes":[dict(variant={"id":i["gid"]},quantity=i["quantity"],originalUnitPriceSet=cash(i["price"]))
                     for i in b["quote"]["lines"]]}
    def draft(q,check):
        check()
        assert writes[-1]["status"]=="submitting"
        return dict(id="fixture-draft",status="OPEN",tags=[TAG,c.quoteId],currencyCode="AED",
                    presentmentCurrencyCode="AED",lineItems=lines,subtotalPriceSet=cash(b["subtotal"]),
                    totalShippingPriceSet=cash(0),totalTaxSet=cash(0),totalDiscountsSet=cash(0),
                    taxesIncluded=False,totalPriceSet=cash(b["subtotal"]))
    def complete(ref,store,check):
        assert writes[-1]["draft"]==ref
        if outcome=="timeout":
            raise TimeoutError()
        return dict(id=ref,status="COMPLETED",order=dict(id="gid://shopify/Order/fixture",name="fixture",
                    fullyPaid=outcome=="PAID",displayFinancialStatus=outcome,createdAt="fixture",
                    lineItems=lines,totalPriceSet=cash(b["subtotal"])))
    provider.create=draft
    provider.complete=complete
    checkout.confirm(record,"owner","s",current,c,provider,lambda:True)
    assert b["draft"]=="fixture-draft"
    assert bool(archive)==(outcome=="PENDING")
    assert b["status"]==("completed" if outcome=="PENDING" else "unknown")


def test_mapping_and_non_integer_money():
    with pytest.raises(HTTPException):
        fils("-0.01")
    line=expected(bag.snapshot())["TALLA-M-003-S"]
    row=dict(sku=line["key"],inventoryPolicy="DENY",
             product=dict(handle="talla-m-003",status="ACTIVE",tags=["sandbox-only","sandbox-inventory"]),
             selectedOptions=[dict(name="Size",value="S"),dict(name="Color",value=line["color"])],
             inventoryItem=dict(tracked=True,inventoryLevel=dict(quantities=[dict(quantity=3)])))
    assert Shopify.validate_variant(row,line)==3
    for change in (dict(size="M"),dict(quantity=4),dict(product="TALLA-M-004")):
        with pytest.raises(HTTPException):
            Shopify.validate_variant(row,line|change)


def test_locked_shirt_single_and_partial_swaps():
    from talla.turns import Turns
    from talla.gemini_stream import SpokenRequest, style_tool
    assert "requested" in style_tool().function_declarations[0].parameters.properties

    async def run():
        async def emit(*args,**kwargs):
            pass
        turns=Turns()
        async def ask(turn,request,**options):
            result=await turns.submit_request(turn,request,Profile(),emit,lambda:True,**options)
            assert result["status"]=="ok",result
            return {i["category"]:i["product_id"] for i in result["outfits"][0]["items"]}

        single=RecommendRequest(prompt="Men dinner: only pants matching the shirt I am wearing")
        first=await ask("1",single)
        assert set(first)=={"trousers"} and turns.current["constraints"]["owned"]==["shirt"]
        q=bag.cat.Request(prompt=single.prompt,**turns.current["constraints"])
        pool=bag.snapshot()
        shirt=next(k for k,v in pool.items() if v["category"]=="shirt")
        with pytest.raises(ValueError):
            bag.cat.validate(pool,q,bag.cat.Choice(ids=[first["trousers"],shirt],reason="extra"))
        second=await ask("2",single,action="swap")
        assert set(second)=={"trousers"} and second!=first
        request=SpokenRequest(section="men",occasion="casual",budget_fils=150000,inclusive=True,
            shoes=True,requested=["trousers","shoes"],owned=["shirt"],owned_style="blue stripe").request()
        pair=await ask("3",request)
        updated=await ask("4",request,action="swap",role="bottom")
        assert set(updated)=={"trousers","shoes"}
        assert updated["shoes"]==pair["shoes"] and updated["trousers"]!=pair["trousers"]
        b=bag.empty("owner")
        current=turns.current
        change=bag.Change(action="add",bagId=b["id"],revision=b["revision"],
                          outfitId=current["outfitId"],version=current["version"])
        bag.modify(b,change,"s",current,Fixture(),False)
        assert {i["product"] for i in b["lines"]}==set(updated.values())
        assert b["subtotal"]==current["outfits"][0]["total_minor"]
    asyncio.run(run())
