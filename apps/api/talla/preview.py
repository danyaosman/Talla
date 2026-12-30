"""Session-private preview state and API. Single process, no public media URLs."""
import asyncio
import os
from . import lab, allowance, identity
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.formparsers import MultiPartParser

from .preview_media import MAX_BYTES, Garment, clean_image, resolve_look


def ident() -> str:
    return uuid4().hex


def now() -> datetime:
    return datetime.now(UTC)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sessionId: str = Field(min_length=1,max_length=128)


class Permission(Input):
    scope: Literal["capture","photoUpload","preview"]
    provider: Literal["mock","gemini"]
    policyVersion: Literal["photo-1"]
    assetIds: list[str] = Field(default_factory=list,max_length=1)
    outfitId: str | None = None
    version: int | None = None
    rank: int = Field(default=1,ge=1,le=3)


class Generate(Input):
    outfitId: str
    version: int = Field(gt=0)
    rank: int = Field(default=1,ge=1,le=3)
    photoId: str
    consentId: str
    regenerateOf: str | None = None


@dataclass
class Job:
    body: Generate
    garments: tuple[Garment,...]
    assets: tuple[str,...]
    info: dict
    output: bytes | None = None
    task: asyncio.Task | None = None

    def mark(self, status: str, **extra) -> None:
        self.info.update(status=status, **extra)
        self.info["events"].append(status)
        if status in {"completed","failed","unknown","cancelled"}:
            self.info["completedAt"] = now().isoformat()

    def discard(self) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
        self.output = None
        self.info.pop("resultAssetId",None)
        if self.info["status"] not in {"cancelled","failed","unknown"}:
            self.mark("cancelled",message="Preview discarded. Dispatched provider work may still be billed.")


@dataclass
class PreviewState:
    permissions: dict = field(default_factory=dict)
    jobs: dict[str,Job] = field(default_factory=dict)
    photo: bytes | None = None
    photo_id: str | None = None
    deadline: datetime | None = None
    upload_grant: str | None = None
    upload_key: tuple | None = None
    attempts: dict = field(default_factory=dict)
    rank: int = 1

    def expire_due(self) -> None:
        # A suspended Cloud Run worker may resume before its timer fires.
        if self.deadline is not None and now() >= self.deadline:
            self.clear()

    def invalidate(self) -> None:
        self.rank = 1
        for job in self.jobs.values():
            job.discard()
        self.permissions = {k:v for k,v in self.permissions.items() if v.scope != "preview"}

    def clear(self) -> None:
        rank = self.rank
        self.invalidate()
        self.rank = rank
        self.photo = self.photo_id = self.upload_grant = self.upload_key = None
        self.deadline = None
        self.permissions.clear()

    def revoke(self, cid: str) -> None:
        self.permissions.pop(cid,None)
        if self.upload_grant == cid:
            self.clear()
        for job in self.jobs.values():
            if cid == job.body.consentId:
                job.discard()


def current(session, body: Generate | Permission) -> dict:
    result = session.turns.current
    if (not result or result["outfitId"] != body.outfitId or result["version"] != body.version
            or result.get("rank",1) != body.rank or session.preview.rank != body.rank):
        raise HTTPException(409,"This outfit changed. Choose the current look.")
    return result


def authorized(session, body: Generate, provider: str) -> None:
    current(session,body)
    state = session.preview
    state.expire_due()
    grant = state.permissions.get(body.consentId)
    if not state.photo or body.photoId != state.photo_id:
        raise HTTPException(404,"Reference missing or deleted. Confirm a photograph first.")
    if not grant or grant.scope != "preview" or grant.provider != provider or (
            grant.outfitId,grant.version,grant.rank,grant.assetIds) != (
            body.outfitId,body.version,body.rank,[body.photoId]):
        raise HTTPException(403,"Confirm processing consent for this photo and outfit.")


def grant_preview(session, body: Permission, provider: str) -> dict:
    state = session.preview
    state.expire_due()
    if body.provider != provider:
        raise HTTPException(403,"Preview provider changed. Refresh first.")
    if body.scope == "preview":
        current(session, body)
        if not state.photo or body.assetIds != [state.photo_id]:
            raise HTTPException(404,"Confirm a current reference first.")
    if not lab.personal() and len(state.permissions) >= 64:
        raise HTTPException(429,"Session consent limit reached.")
    cid = ident()
    state.permissions[cid] = body
    return {"consentId":cid,"expiresAt":session.expires}


class PrivateMultipart(MultiPartParser):
    # Keep even the largest permitted upload in memory, never spool a personal file to disk.
    spool_max_size = MAX_BYTES + 65536


async def read_photo(request: Request, consent: str) -> bytes:
    async def limited():
        count = 0
        async for chunk in request.stream():
            count += len(chunk)
            if count > MAX_BYTES + 32768:
                raise HTTPException(413,"Photo exceeds the upload limit.")
            yield chunk
    try:
        form = await PrivateMultipart(request.headers,limited(),max_files=1,max_fields=2).parse()
        try:
            if form.get("purpose") != "reference" or form.get("uploadConsentId") != consent:
                raise HTTPException(403,"Photo consent mismatch.")
            file = form["file"]
            raw = await file.read(MAX_BYTES+1)
            return (await asyncio.to_thread(clean_image,raw,file.content_type))[0]
        finally:
            await form.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422,"Choose one valid photograph.") from exc


class PreviewService:
    def __init__(self, provider, *, timeout: float = 165):
        self.provider = provider
        self.timeout = timeout
        self.usage: dict[str,list[float]] = {}
        self.limit = min(2,int(os.getenv("VTO_SESSION_LIMIT","2")))
        self.daily = int(os.getenv("VTO_USER_LIMIT","6"))

    def reserve(self, session, body: Generate, key: str, garments: tuple, assets: tuple) -> Job:
        state = session.preview
        authorized(session,body,self.provider.name)
        if key in state.attempts:
            existing = state.attempts[key]
            if existing.body != body:
                raise HTTPException(409,"Idempotency key already used.")
            return existing
        same = [j for j in state.jobs.values() if j.body.photoId == body.photoId and (j.body.outfitId,j.body.version,j.body.rank) ==
                (body.outfitId,body.version,body.rank)]
        if lab.personal():
            if identity.production() and len(same) >= 2:
                raise HTTPException(429,"Only one regeneration per look.")
            if any(j.body.consentId == body.consentId for j in state.jobs.values()):
                raise HTTPException(409,"This image request was already submitted.")
            if same and (same[-1].info["status"] not in ("failed","cancelled","completed","unknown")
                         or same[-1].body.consentId == body.consentId):
                raise HTTPException(409,"Wait for the current preview and confirm again.")
            if body.regenerateOf != (same[-1].info["jobId"] if same else None):
                raise HTTPException(409,"Preview changed. Check the latest result.")
        elif body.regenerateOf:
            if len(same)!=1 or same[0].info["jobId"] != body.regenerateOf or (
                same[0].info["status"]!="completed" or same[0].body.photoId != body.photoId
                or same[0].body.consentId == body.consentId):
                raise HTTPException(409,"Regeneration needs a completed original and fresh consent.")
        elif same:
            raise HTTPException(409,"A preview already exists for this revision. Check its status.")
        user = sha256(session.uid.encode()).hexdigest()
        recent = [t for t in self.usage.get(user,[]) if monotonic()-t < 86400]
        if not lab.personal() and (len(state.jobs) >= self.limit or len(recent) >= self.daily):
            raise HTTPException(429,"Preview allowance exhausted.",headers={"Retry-After":"900"})
        self.provider.reserve(session.uid)
        self.usage[user] = recent+[monotonic()]
        jid = ident()
        job = Job(body,garments,assets,dict(jobId=jid,status="pending",events=["pending"],
            createdAt=now().isoformat(),provider=self.provider.name,model=self.provider.model,
            promptVersion="v1",outfitId=body.outfitId,version=body.version,rank=body.rank,
            photoId=body.photoId,productIds=[g.product for g in garments],
            variants=[g.variant for g in garments],garmentAssets=assets))
        state.jobs[jid] = state.attempts[key] = job
        return job

    async def run(self, session, job: Job, active) -> None:
        start = monotonic()
        def check() -> None:
            if not active() or job.info["status"]=="cancelled":
                raise HTTPException(409,"Session expired or cancelled.")
            authorized(session,job.body,self.provider.name)
            if resolve_look(current(session,job.body),job.body.rank) != job.garments:
                raise HTTPException(409,"Garment selection changed.")
        try:
            async with asyncio.timeout(self.timeout):
                job.mark("validating")
                check()
                job.mark("preparing")
                images = await asyncio.to_thread(self.provider.references,job.garments)
                if tuple(i[0] for i in images) != job.assets:
                    raise HTTPException(403,"Reference approval changed.")
                check()
                await allowance.reserve("TRYON")
                check()
                job.mark("generating")
                data,mime,usage,cost = await self.provider.edit(session.preview.photo,job.garments,images)
                if job.info["status"]=="cancelled":
                    return
                job.mark("finalizing",usage=usage,estimatedUsd=cost)
                output,dimensions = await asyncio.to_thread(clean_image,data,mime,output=True)
                if self.provider.name=="gemini":
                    if output == session.preview.photo:
                        raise HTTPException(502,"Gemini returned the original photograph.")
                    fresh = await asyncio.to_thread(self.provider.references,job.garments)
                    if tuple(i[0] for i in fresh) != job.assets:
                        raise HTTPException(403,"Garment authorization changed.")
                check()
                job.output = output
                job.mark("completed",resultAssetId=ident(),dimensions=dimensions)
        except asyncio.CancelledError:
            job.task = None
            job.discard()
        except TimeoutError:
            job.mark("unknown",code="TIMEOUT",message="Timed out. The provider may still charge. No retry was sent.")
        except HTTPException as exc:
            message = exc.detail
            job.mark("failed",code=str(exc.status_code),message=message)
        except Exception:
            job.mark("unknown",code="UNCONFIRMED",message="Preview interrupted during "+job.info["status"]+
                     ". Check usage before starting again.")
        finally:
            job.info["latencyMs"] = round((monotonic()-start)*1000)
            if self.provider.name=="gemini":
                lab.record("preview_finished",start,events=job.info["events"],code=job.info.get("code"))

def mount(router: APIRouter, principal, sessions, owned, service: PreviewService) -> None:
    def find(uid: str, ref: str):
        for session in sessions.values():
            state = session.preview
            if session.uid != uid:
                continue
            state.expire_due()
            if session.expires>now() and (
                state.photo_id==ref or ref in state.jobs or ref in state.permissions or
                any(j.info.get("resultAssetId")==ref for j in state.jobs.values())):
                return session
        raise HTTPException(404,"Private reference unavailable or expired.")

    @router.post("/assets",status_code=201)
    async def upload(request: Request, uid: str=Depends(principal),
                     consent: str=Header(alias="Upload-Consent-Id"),
                     key: str=Header(alias="Idempotency-Key",min_length=1,max_length=128)) -> dict:
        session = find(uid,consent)
        state = session.preview
        grant = state.permissions.get(consent)
        if not grant or grant.scope not in ("capture","photoUpload"):
            raise HTTPException(403,"Confirm photo processing first.")
        photo = await read_photo(request,consent)
        owned(grant.sessionId,uid)
        if consent not in state.permissions:
            raise HTTPException(403,"Consent revoked.")
        entry = (key,sha256(photo).digest())
        if state.upload_grant == consent:
            if entry != state.upload_key:
                raise HTTPException(409,"Confirm replacement separately.")
        else:
            state.clear()
            state.permissions[consent] = grant
            state.upload_grant, state.upload_key = consent, entry
            state.photo, state.photo_id = photo, ident()
            photo_id = state.photo_id
            def expire() -> None:
                if state.photo_id == photo_id:
                    state.clear()
            ttl = max(1, int(os.getenv("TALLA_MEDIA_MINUTES", "15"))) * 60
            state.deadline = now() + timedelta(seconds=ttl)
            asyncio.get_running_loop().call_later(ttl, expire)
        return dict(assetId=state.photo_id,contentType="image/jpeg",expiresAt=min(session.expires, state.deadline))

    @router.get("/assets/{ref}")
    async def fetch(ref: str, uid: str=Depends(principal)) -> Response:
        session = find(uid,ref)
        state = session.preview
        data = state.photo if state.photo_id==ref else None
        for job in state.jobs.values():
            if job.info.get("resultAssetId")==ref:
                authorized(session,job.body,service.provider.name)
                data = job.output
        if not data:
            raise HTTPException(404,"Private image unavailable.")
        return Response(data,media_type="image/jpeg",headers={"Cache-Control":"private, no-store",
                                                            "X-Content-Type-Options":"nosniff"})

    @router.delete("/assets/{ref}",status_code=204)
    async def delete(ref: str, uid: str=Depends(principal)) -> Response:
        state = find(uid,ref).preview
        if state.photo_id==ref:
            state.clear()
        else:
            for job in state.jobs.values():
                if job.info.get("resultAssetId")==ref:
                    job.discard()
        return Response(status_code=204)

    @router.post("/tryons",status_code=202)
    async def generate(body: Generate, uid: str=Depends(principal),
                       key: str=Header(alias="Idempotency-Key",min_length=1,max_length=128)) -> dict:
        session = owned(body.sessionId,uid)
        state = session.preview
        authorized(session,body,service.provider.name)
        if key in state.attempts:
            job = state.attempts[key]
            if job.body!=body:
                raise HTTPException(409,"Key already used.")
            return job.info.copy()
        allowance.require_verified()
        if identity.production() and not all(allowance.LIMITS["TRYON"]):
            raise HTTPException(429, "Virtual try-on is disabled.")
        garments = resolve_look(current(session,body),body.rank)
        images = await asyncio.to_thread(service.provider.references,garments)
        def active() -> bool:
            return sessions.get(body.sessionId) is session and session.expires>now()
        if not active():
            raise HTTPException(409,"Session expired.")
        job = service.reserve(session,body,key,garments,tuple(i[0] for i in images))
        if job.task is None:
            job.task = asyncio.create_task(service.run(session,job,active))
        return job.info.copy()

    @router.get("/tryons/{jid}")
    async def status(jid: str, uid: str=Depends(principal)) -> dict:
        job = find(uid,jid).preview.jobs.get(jid)
        if not job:
            raise HTTPException(404,"Preview unavailable.")
        if identity.production() and job.task:
            await asyncio.wait([job.task], timeout=4)
        return job.info

    @router.delete("/tryons/{jid}",status_code=204)
    async def cancel(jid: str, uid: str=Depends(principal)) -> Response:
        job = find(uid,jid).preview.jobs.get(jid)
        if not job:
            raise HTTPException(404,"Preview unavailable.")
        job.discard()
        return Response(status_code=204)
