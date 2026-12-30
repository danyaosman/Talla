"""Single-process synthetic transport fixture for local development."""
import asyncio
from . import preview, allowance, identity
from .preview import PreviewState
from .opening import CallOpening
from .image_provider import image_provider
import json
import math
import secrets
import struct
from dataclasses import dataclass, field
from .turns import Turns
from .studio import Profile, RecommendRequest, select_look, snapshot as catalog_snapshot
from .turns import LocalDirector
from . import catalog_lab as cat
from datetime import UTC, datetime, timedelta
from typing import Callable, Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Response, WebSocket
from pydantic import BaseModel, ConfigDict, Field
from starlette.websockets import WebSocketDisconnect


def now() -> datetime:
    return datetime.now(UTC)


def identifier() -> str:
    return secrets.token_urlsafe(24)


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    locale: Literal["en"]
    timezone: Literal["Asia/Dubai"]
    mode: Literal["mixed"]


class TextTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    turnId: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=3, max_length=300)
    baseVersion: int | None = Field(ge=0)


class LookChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    outfitId: str
    version: int
    rank: int = Field(ge=1,le=3)
    replaceId: str | None = None


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sessionId: str
    scope: Literal["live"]
    provider: Literal["mock", "gemini"]
    policyVersion: Literal["local-1","manual-1"]
    microphone: bool = Field(default=False, strict=True)
    camera: bool = Field(default=False, strict=True)


@dataclass
class Session:
    uid: str
    expires: datetime
    consent: str = ""
    opening: CallOpening = field(default_factory=CallOpening)
    inputs: tuple[bool,bool] = (False,False)
    ticket: str = ""
    deadline: datetime | None = None
    generation: str = ""
    turns: Turns = field(default_factory=Turns)
    preview: PreviewState = field(default_factory=PreviewState)


Key = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]
TONE = b"\x03" + b"".join(
    struct.pack("<h", int(900 * math.sin(i * math.tau * 330 / 24000)))
    for i in range(24000)
)


def new_session(sessions: dict, sid: str, uid: str) -> Session:
    session = Session(uid, now()+timedelta(minutes=15))
    def purge() -> None:
        session = sessions.get(sid)
        if session is not None:
            remaining = (session.expires-now()).total_seconds()
            if remaining > 0:
                asyncio.get_running_loop().call_later(remaining,purge)
                return
            session.preview.clear()
            del sessions[sid]
    asyncio.get_running_loop().call_later(900,purge)
    def activate(rank: int) -> None:
        session.preview.invalidate()
        session.preview.rank = rank
    session.turns.on_commit = activate
    return session


def routes(principal, origin: str, provider="mock", transport=None, profiles=None, *, verify_access: Callable[[str], tuple[str, int]], manual: bool = False, sessions=None, images=None, model=None, replies=None) -> APIRouter:
    router = APIRouter(prefix="/v1")
    profiles = {} if profiles is None else profiles
    sessions = {} if sessions is None else sessions
    service = preview.PreviewService(images or image_provider())
    replies = {} if replies is None else replies

    def once(uid, path, key, body, operation):
        for k, (_, _, expiry) in list(replies.items()):
            if expiry <= now():
                del replies[k]
        index = uid, path, key
        if index not in replies:
            entry = body, operation(), now() + timedelta(minutes=15)
            replies[index] = entry
            def expire_reply() -> None:
                if index in replies and replies[index][2] <= now():
                    del replies[index]
            asyncio.get_running_loop().call_later(900, expire_reply)
        previous, reply, _ = replies[index]
        if previous != body:
            raise HTTPException(409, "Key already used")
        return reply

    def owned(sid: str, uid: str) -> Session:
        s = sessions.get(sid)
        if not s or s.uid != uid or s.expires <= now():
            raise HTTPException(404, "Session unavailable")
        return s

    preview.mount(router,principal,sessions,owned,service)

    @router.post("/sessions", status_code=201)
    async def start(body: Start, key: Key, uid: str = Depends(principal)):
        def create():
            for sid, old in list(sessions.items()):
                if old.uid == uid or old.expires <= now():
                    old.preview.clear()
                    del sessions[sid]
            sid = identifier()
            sessions[sid] = new_session(sessions,sid,uid)
            return {"sessionId": sid, "snapshot": {"status": "new"},
                    "expiresAt": sessions[sid].expires}
        return once(uid, "start", key, body, create)

    @router.delete("/sessions")
    async def leave(uid: str=Depends(principal)):
        for key in list(replies):
            if key[0] == uid:
                del replies[key]
        for sid,s in list(sessions.items()):
            if s.uid==uid:
                s.preview.clear()
                del sessions[sid]
        return Response(status_code=204)

    @router.get("/sessions/{sid}")
    async def snapshot(sid: str, uid: str = Depends(principal)) -> dict:
        session = owned(sid, uid)
        session.preview.expire_due()
        return dict(sessionId=sid, expiresAt=session.expires, snapshot=dict(
            currentLook=session.turns.current, version=session.turns.version,
            lastTurn=session.turns.last,photoId=session.preview.photo_id,mediaExpiresAt=session.preview.deadline,
            previewProvider=service.provider.name,rank=session.preview.rank,
            previews=[j.info for j in session.preview.jobs.values()]))

    @router.post("/sessions/{sid}/turns", status_code=202)
    async def submit(sid: str, body: TextTurn, key: Key, uid: str = Depends(principal)) -> dict:
        session = owned(sid, uid)
        turns = session.turns
        if provider != "mock" and model is None:
            raise HTTPException(403, "Synthetic audio only in provider tests")
        def begin() -> dict:
            if body.turnId in turns.seen or turns.running or body.baseVersion != (turns.version or None):
                raise HTTPException(409, "Refresh the current look")
            return {"runId":identifier()}

        reply = once(uid, ("turn", sid), key, body, begin)
        if body.turnId not in turns.seen:
            async def no_socket_event(*args, **kwargs) -> None:
                pass
            await turns.submit_request(body.turnId, RecommendRequest(prompt=body.text),
                                       await asyncio.to_thread(profiles.get,uid,Profile()), no_socket_event,
                                       lambda: sessions.get(sid) is session and session.expires > now(),
                                       model=model, run_id=reply["runId"])
        return reply

    @router.post("/sessions/{sid}/looks")
    async def choose_look(sid: str, body: LookChange, key: Key, uid: str=Depends(principal)) -> dict:
        s = owned(sid,uid)
        original = s.turns.current
        if (uid,("looks",sid),key) in replies:
            return once(uid,("looks",sid),key,body,lambda:None)
        if not original or original["outfitId"]!=body.outfitId or original["version"]!=body.version:
            raise HTTPException(409,"Refresh the current outfit.")
        look = next((o for o in original["outfits"] if o["rank"]==body.rank),None)
        if not look or s.turns.running:
            raise HTTPException(409,"Look unavailable.")
        result = dict(original)
        if body.replaceId:
            ids = [i["product_id"] for i in look["items"]]
            if body.rank!=s.preview.rank or body.replaceId not in ids:
                raise HTTPException(409,"Select a garment from the current look.")
            role = cat.group(catalog_snapshot()[body.replaceId])
            q = cat.Request(prompt="Replace one piece",**original["constraints"])
            result = await select_look(q,model or LocalDirector(),history=s.turns.presented,locked=[i for i in ids if i!=body.replaceId],
                                       swap=(body.replaceId,role))
            result["mode"]="adk" if model else "mock"
        if owned(sid,uid).turns.current is not original or s.turns.running:
            raise HTTPException(409,"The outfit changed during selection.")
        def commit():
            s.preview.invalidate()
            s.preview.rank = 1 if body.replaceId else body.rank
            s.turns.version += 1
            result.update(outfitId=body.outfitId,version=s.turns.version,sessionId=sid,rank=s.preview.rank)
            s.turns.remember(result)
            return result
        return once(uid,("looks",sid),key,body,commit)

    @router.post("/consents", status_code=201)
    async def grant(body: Consent | preview.Permission, key: Key, uid: str = Depends(principal)):
        if isinstance(body,preview.Permission):
            session = owned(body.sessionId,uid)
            return once(uid,("photo",body.sessionId),key,body,
                        lambda: preview.grant_preview(session,body,service.provider.name))
        if manual != (body.policyVersion == "manual-1") or manual != (body.microphone or body.camera):
            raise HTTPException(403, "Media scope mismatch")
        if body.provider != provider:
            raise HTTPException(403, "Provider mismatch")
        s = owned(body.sessionId, uid)

        def create():
            s.inputs = (body.microphone, body.camera)
            s.consent = identifier()
            s.opening = CallOpening()
            return {"consentId": s.consent, "expiresAt": s.expires}
        return once(uid, "consent", key, body, create)

    @router.post("/sessions/{sid}/tickets", status_code=201)
    async def issue(sid: str, key: Key, uid: str = Depends(principal)):
        s = owned(sid, uid)
        if provider == "gemini":
            allowance.require_verified()

        def create():
            if not s.consent:
                raise HTTPException(403, "Live consent required")
            s.ticket = identifier()
            s.deadline = min(s.expires, now() + timedelta(seconds=30))
            return {"ticket": s.ticket, "expiresAt": s.deadline}
        return once(uid, ("ticket", sid), key, None, create)

    @router.delete("/consents/{cid}")
    async def revoke(cid: str, uid: str = Depends(principal)):
        for s in sessions.values():
            if s.uid == uid and cid in s.preview.permissions:
                s.preview.revoke(cid)
                return Response(status_code=204)
            if s.uid == uid and cid == s.consent:
                s.consent = s.ticket = ""
                return Response(status_code=204)
        raise HTTPException(404, "Consent unavailable")

    @router.delete("/sessions/{sid}")
    async def end(sid: str, uid: str = Depends(principal)):
        owned(sid, uid).preview.clear()
        del sessions[sid]
        return Response(status_code=204)

    @router.websocket("/sessions/{sid}/live")
    async def live(ws: WebSocket, sid: str):
        if ws.headers.get("origin") != origin:
            return await ws.close(1008)
        await ws.accept()
        try:
            auth = await asyncio.wait_for(ws.receive_json(), 5)
            if not isinstance(auth, dict) or auth.get("type") != "auth":
                return await ws.close(1008)
            token = auth.pop("idToken", "")
            uid, expiry = await asyncio.to_thread(verify_access, token)
            s = sessions.get(sid)
            if (not s or s.uid != uid or s.expires <= now() or expiry <= now().timestamp()
                    or auth.get("lookVersion", s.turns.version) != s.turns.version
                    or not s.ticket or auth.get("ticket") != s.ticket
                    or not s.deadline or now() >= s.deadline or not s.consent
                    or auth.get("liveConsentId") != s.consent):
                return await ws.close(1008)
            s.ticket = ""
            generation = identifier()
            if model is not None:
                from .shopping import change
                ws.state.shopping = lambda cmd,key,active: change(s.uid,sid,sessions,cmd,key,model,active)
            ws.state.inputs = s.inputs
            ws.state.opening = s.opening
            ws.state.turns = s.turns
            ws.state.profile = lambda: profiles.get(s.uid, Profile())
            def active() -> bool:
                valid = (
                    authorized and now().timestamp() < expiry and sessions.get(sid) is s and s.expires > now()
                    and s.generation == generation and s.consent == auth["liveConsentId"])
                if valid and model and s.expires < now()+timedelta(minutes=10):
                    s.expires = now()+timedelta(minutes=15)
                return valid
            authorized = True

            async def recheck() -> None:
                nonlocal authorized
                try:
                    while active():
                        await asyncio.sleep(60)
                        if (await asyncio.to_thread(verify_access, token))[0] != uid:
                            return
                finally:
                    authorized = False

            if provider == "gemini":
                allowance.actor.set((uid, None))
                await allowance.reserve("CALL", generation)
            s.generation = generation
            monitor = asyncio.create_task(recheck())
            try:
                async with asyncio.timeout(allowance.SECONDS if identity.production() else None):
                    if active():
                        await (transport or stream)(ws, sid, generation, active)
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
                if identity.production():
                    await allowance.reserve("CALL", generation, release=True)
        except WebSocketDisconnect:
            return
        except (HTTPException, TimeoutError, ValueError, KeyError, TypeError):
            await ws.close(1008)
        except Exception:
            try:
                await ws.close(1011, "Call interrupted. Reconnect when ready.")
            except (RuntimeError, WebSocketDisconnect):
                pass

    return router


async def stream(ws: WebSocket, sid: str, generation: str, active) -> None:
    seq = audio = frames = 0
    mic = camera = False
    last_frame = 0.0

    async def emit(kind: str, *, run_id=None, turn_id=None, **payload):
        nonlocal seq
        seq += 1
        await ws.send_json(dict(v=1, type=kind, seq=seq, generationId=generation,
                                sessionId=sid, runId=run_id, turnId=turn_id,
                                at=now().isoformat(), payload=payload))

    await emit("session.started", status="mock")
    while active():
        try:
            msg = await asyncio.wait_for(ws.receive(), 1)
        except TimeoutError:
            continue
        if msg["type"] == "websocket.disconnect":
            return
        if not active():
            break
        data = msg.get("bytes")
        if data is not None:
            if len(data) > 524289:
                return await ws.close(1009)
            if mic and len(data) == 641 and data[0] == 1:
                audio += 1
                if audio % 250 == 1:
                    await emit("caption.delta", speaker="Mock stylist",
                               text="Audio sample received. Playing a test tone.", final=True)
                    await emit("audio.start", speaker="Mock stylist")
                    await ws.send_bytes(TONE)
                    await emit("audio.end", speaker="Mock stylist")
            elif camera and data.startswith(b"\x02\xff\xd8") and data.endswith(b"\xff\xd9"):
                clock = asyncio.get_running_loop().time()
                if clock - last_frame >= 0.9:
                    last_frame = clock
                    frames += 1
                    if frames == 1:
                        await emit("caption.delta", speaker="Mock stylist",
                                   text="Camera sample received.", final=True)
            else:
                break
            continue
        control = json.loads(msg["text"])
        if not isinstance(control, dict):
            break
        kind = control.get("type")
        if kind == "media.set":
            payload = control["payload"]
            mic, camera = payload["mic"], payload["camera"]
            if type(mic) is not bool or type(camera) is not bool:
                break
        elif kind == "style.sample":
            presets = {"dinner": "Men's dinner with shoes under AED 500",
                       "office": "Office separates",
                       "modest": "Modest family gathering with a layer"}
            preset = control.get("payload", {}).get("preset", "dinner")
            prompt = presets[preset]
            turn = control.get("turnId") or identifier()
            if not isinstance(turn, str) or len(turn) > 100:
                break
            if turn in ws.state.turns.seen:
                continue
            await emit("caption.delta", speaker="Mock request", text=prompt, final=True)
            result = await ws.state.turns.submit_request(
                turn, RecommendRequest(prompt=prompt), await asyncio.to_thread(ws.state.profile), emit, active)
            if active() and result and result["outfits"]:
                look = result["outfits"][0]
                names = ", ".join(i["name"] for i in look["items"])
                await emit("caption.delta", speaker="Mock stylist",
                           text=f"{names}. AED {look['total_minor']/100:.2f}. Stock unverified.", final=True)
        elif kind == "turn.interrupt":
            await emit("audio.end", speaker="Mock stylist", interrupted=True)
        elif kind == "ping":
            await emit("pong", status="mock", audioPackets=audio, cameraFrames=frames)
        elif kind == "session.end":
            await emit("session.ended", status="ended")
            return await ws.close()
        else:
            break
    await ws.close(1008)
