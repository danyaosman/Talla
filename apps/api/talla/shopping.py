"""One shopping service for authenticated Studio requests and Live actions."""
import asyncio
import time
from datetime import UTC,datetime
from typing import Callable

from fastapi import APIRouter,Depends,HTTPException,Header
from google.api_core.exceptions import GoogleAPICallError
from google.genai import types
from pydantic import ValidationError

from .bag import (PENDING,Action,Change,Record,binding,empty,event,look_data,modify,
                  prepare,resolve,validate_change)
from .checkout import Confirmation,confirm,reconcile
from .shop_catalog import digest
from .shopify import Shopify,require
from .studio import cat,select_look

shop=Shopify()


async def io(fn: Callable,*args):
    try:
        return await asyncio.to_thread(fn,*args)
    except GoogleAPICallError:
        raise HTTPException(503,"Shopping storage unavailable. Check the Firestore emulator.") from None
    except (KeyError,IndexError,TypeError,ValueError):
        raise HTTPException(502,"Unexpected shopping data. Refresh your bag.") from None


def view(b: dict, sessions: dict) -> dict:
    public={k:v for k,v in b.items() if k not in ("uid","seen","sizes","owned","draft","approvedAt")}
    q=b["quote"]
    if q:
        public["quote"]={k:q[k] for k in ("id","digest","expires","costs","version","outfitId","sessionId")}
    if b["status"]=="quoted":
        s=sessions.get(b["sessionId"])
        current=s.turns.current if s else None
        if not (s and s.uid==b["uid"] and current and s.expires>datetime.now(UTC)
                and q["expires"]>time.time() and current["version"]==q["version"]
                and current["outfitId"]==q["outfitId"]):
            public.update(status="open",quote=None,error="Quote changed or expired. Review again.")
    if public["quote"]:
        public.update(lines=q["lines"],subtotal=q["costs"]["subtotal"])
    return public


async def change(uid: str, sid: str, sessions: dict, cmd: Action, token: str, model,
                 active: Callable[[],bool]) -> dict:
    session=sessions.get(sid)
    original=session.turns.current if session else None
    record=await io(Record,uid)
    b=record.bag
    if cmd.action=="get" or token in b["seen"]:
        return view(b,sessions)
    session=sessions.get(sid)
    require(session and session.uid==uid and active(),"Styling session unavailable.",404)
    current=session.turns.current
    require(current is original and not session.turns.running and session.expires>datetime.now(UTC),"Look changed. Review again.")
    require(current,"Request an outfit first.")
    if not isinstance(cmd,Change):
        cmd=Change(**cmd.model_dump(),bagId=b["id"],revision=b["revision"],
                   outfitId=current["outfitId"],version=current["version"])
    validate_change(b,cmd,current)
    event(b,"Shopping request understood")
    replacement=None
    target=current
    if cmd.action=="replace":
        pool,ids,q=look_data(current)
        matches=resolve(cmd.items,[i["product"] for i in b["lines"]],pool)
        require(len(matches)==1,"Which bag item should change?",422)
        old=matches[0]
        role=cat.group(pool[old])
        base=next((i for i in ids if cat.group(pool[i])==role),None)
        require(base,"Choose a current outfit containing this garment type.")
        locked=[i for i in ids if i!=base]
        q.excluded=list(set(q.excluded+[old]+b["owned"]))
        if cmd.cheaper:
            ceiling=sum(cat.price(pool[i]) for i in locked)+cat.price(pool[old])-1
            if q.budget is None or ceiling<q.budget:
                q.budget,q.inclusive=ceiling,True
        require(model is not None,"Style Director unavailable.")
        result=await select_look(q,model,locked=locked,swap=(old,role))
        replacement=next(i["product_id"] for i in result["outfits"][0]["items"] if i["product_id"] not in locked)
        # Bind the alternative to the originating revision, not the tighter search ceiling.
        result["constraints"].update(budget=current["constraints"]["budget"],
                                     inclusive=current["constraints"]["inclusive"])
        target=dict(result,outfitId=current["outfitId"],version=current["version"])
        # A bag swap does not change the displayed look or render a new preview.
    if cmd.action=="quote":
        await io(prepare,b,sid,current,shop)
    else:
        session.preview.expire_due()
        preview_ok=any(j.info["status"]=="completed" and j.body.version==current["version"]
                       and j.body.outfitId==current["outfitId"] and j.body.rank==session.preview.rank==current.get("rank",1)
                       and j.body.photoId==session.preview.photo_id and j.output for j in session.preview.jobs.values())
        await io(modify,b,cmd,sid,target,shop,preview_ok,replacement)
    require(active() and not session.turns.running and current is session.turns.current,"Look changed. Review again.")
    b["seen"][token]=True
    await io(record.save)
    return view(b,sessions)


def routes(principal, sessions: dict, model) -> APIRouter:
    router=APIRouter(prefix="/v1/shopping")

    def active(uid: str,sid: str) -> bool:
        s=sessions.get(sid)
        return bool(s and s.uid==uid and s.expires>datetime.now(UTC))

    @router.get("")
    async def read(uid: str=Depends(principal)) -> dict:
        return view((await io(Record,uid)).bag,sessions)

    @router.post("/sessions/{sid}")
    async def edit(sid: str,body: Change,key: str=Header(alias="Idempotency-Key",min_length=1,max_length=128),
                   uid: str=Depends(principal)) -> dict:
        require(active(uid,sid),"Session unavailable.",404)
        return await change(uid,sid,sessions,body,digest(["ui",key]),model,lambda:active(uid,sid))

    @router.post("/confirm")
    async def submit(body: Confirmation,uid: str=Depends(principal)) -> dict:
        record=await io(Record,uid)
        b=record.bag
        if b["quote"] and b["quote"]["id"]==body.quoteId and b["status"] in PENDING|{"completed"}:
            return view(b,sessions)
        previous=await io(record.receipt,body.quoteId)
        if previous:
            return dict(status="completed",receipt=previous,lines=previous["lines"],events=[],id=previous["reference"])
        sid=b["sessionId"]
        require(active(uid,sid),"Start a session and review your bag again.")
        session=sessions[sid]
        current=session.turns.current
        await io(confirm,record,uid,sid,current,body,shop,
                 lambda:active(uid,sid) and current is session.turns.current)
        return view(record.bag,sessions)

    @router.post("/reconcile")
    async def reconcile_order(uid: str=Depends(principal)) -> dict:
        record=await io(Record,uid)
        await io(reconcile,record,shop)
        return view(record.bag,sessions)

    @router.get("/receipts/{key}")
    async def read_order(key: str,uid: str=Depends(principal)) -> dict:
        require(len(key)==38 and key.startswith("talla-"),"Receipt unavailable.",404)
        result=await io((await io(Record,uid)).receipt,key)
        require(result,"Receipt unavailable.",404)
        return result

    @router.post("/new/{bag_id}")
    async def new(bag_id: str,uid: str=Depends(principal)) -> dict:
        record=await io(Record,uid)
        require(record.bag["id"]==bag_id and record.bag["status"]=="completed","Finish the current order first.")
        record.bag=empty(uid)
        await io(record.save)
        return view(record.bag,sessions)
    return router


def selected_tool() -> types.FunctionDeclaration:
    return types.FunctionDeclaration(name="add_selected_outfit_to_bag",
        description="Add every purchasable piece in the active selected outfit, including after try-on. No IDs needed.",
        parameters=types.Schema(type="OBJECT",properties={
            "preview":types.Schema(type="BOOLEAN",description="True when explicitly referring to a completed try-on")}))


def tool() -> types.FunctionDeclaration:
    refs=types.Schema(type="ARRAY",items=types.Schema(type="STRING"))
    return types.FunctionDeclaration(name="shopping_bag",description=(
        "Sandbox bag only. Refer to individual items by unique categories: shirt, top, trousers, "
        "bottom, outerwear (blazer), shoes, dress, abaya, belt, handbag, skirt, jeans, accessory. "
        "For add omit items for entire current outfit, use exclude for exceptions, owned for owned garments. "
        "Set preview true for references to generated images. Use update with one item for size or quantity. "
        "Use replace for explicit bag swaps and cheaper=true if requested. Quote for order or confirm requests."),
        parameters=types.Schema(type="OBJECT",required=["action"],properties={
          "action":types.Schema(type="STRING",enum=["get","add","update","remove","replace","clear","quote"]),
          "items":refs,"exclude":refs,"owned":refs,"size":types.Schema(type="STRING"),
          "quantity":types.Schema(type="INTEGER"),"preview":types.Schema(type="BOOLEAN"),
          "cheaper":types.Schema(type="BOOLEAN")}))


async def deliver(session,call,state,emit,active) -> None:
    try:
        if call.name=="add_selected_outfit_to_bag":
            args=call.args or {}
            require(set(args)<={"preview"},"Please select a look first.")
            command=Action(action="add",**args)
        else:
            command=Action.model_validate(call.args)
        data=await state.shopping(command,digest(["live",call.id]),active)
        response=dict(status=data["status"],currency="AED",retailerStock="unverified",
            needsSize=[dict(name=i["name"],category=i["category"],options=i["options"]) for i in data["lines"] if not i["size"]],
            lines=[{k:i[k] for k in ("category","name","size","options","quantity","price","sandboxSize")}
                   for i in data["lines"]],subtotalFils=data["subtotal"],
            quoteFils=data["quote"]["costs"] if data["quote"] else None)
        if active():
            await emit("shopping.updated",bag=data)
    except Exception as exc:
        message=exc.detail if isinstance(exc,HTTPException) else "Clarify your bag request." if isinstance(
            exc,ValidationError) else "Shopping unavailable. Check the bag."
        response=dict(status="failed",message=message)
        if active():
            await emit("shopping.failed",message=message)
    if active():
        await session.send_tool_response(function_responses=[
            types.FunctionResponse(id=call.id,name=call.name,response=response)])
