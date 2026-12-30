"""Private saves and deletion. No agent receives these routes as tools."""
import asyncio
import logging
import os
import time
from typing import TYPE_CHECKING, Callable

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from firebase_admin import auth
from google.cloud.firestore import Client, FieldFilter
from google.cloud.firestore_v1.document import DocumentReference
from google.cloud.firestore_v1.collection import CollectionReference
from pydantic import BaseModel, ConfigDict, Field

from .bag import PENDING
from .preview import now
from .shop_catalog import digest

if TYPE_CHECKING:
    from .live import Session

CHUNK = 800_000
OPTIONS = {"timeout": 5, "retry": None}
GUEST_DAYS = max(1, int(os.getenv("TALLA_GUEST_DAYS", "30")))
next_sweep = 0.0


class Save(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    sessionId: str = Field(max_length=128)
    outfitId: str = Field(max_length=128)
    version: int
    rank: int
    asset: str | None = Field(default=None, min_length=1, max_length=128)


def selection(session: "Session | None", uid: str, body: Save) -> tuple[list[str], bytes]:
    if not session or session.uid != uid or session.expires <= now():
        raise HTTPException(404, "Session expired.")
    current = session.turns.current
    if not current or (current["outfitId"], current["version"], current.get("rank", 1)) != (
            body.outfitId, body.version, body.rank):
        raise HTTPException(409, "Look changed. Review your selection.")
    look = next(o for o in current["outfits"] if o["rank"] == body.rank)
    image = b""
    if body.asset:
        session.preview.expire_due()
        image = next((j.output for j in session.preview.jobs.values()
                      if j.info.get("resultAssetId") == body.asset and j.info["status"] == "completed"
                      and j.info["provider"] == "gemini" and j.output != session.preview.photo
                      and j.body.outfitId == body.outfitId and j.body.rank == body.rank
                      and j.body.version == body.version), None)
        if not image:
            raise HTTPException(404, "Preview expired. Choose an available preview.")
    return [item["name"] for item in look["items"]], image


def looks(db: Client, uid: str) -> CollectionReference:
    return db.collection("users").document(uid).collection("looks")


def persist(db: Client, uid: str, names: list[str], image: bytes, key: str) -> None:
    ref = looks(db, uid).document(key)
    if ref.get(**OPTIONS).exists:
        return
    if len(list(looks(db, uid).limit(20).stream(**OPTIONS))) >= 20:
        raise HTTPException(409, "Delete a saved look before saving another.")
    if len(image) > 8_000_000:
        raise HTTPException(413, "Preview too large to save. Use download instead.")
    batch = db.batch()
    chunks = range(0, len(image), CHUNK)
    batch.create(ref, dict(names=names, parts=len(chunks), saved=int(time.time())))
    for i, offset in enumerate(chunks):
        batch.create(ref.collection("image").document(str(i)), {"jpeg": image[offset:offset+CHUNK]})
    batch.commit(**OPTIONS)


def remove(db: Client, ref: DocumentReference) -> None:
    data = ref.get(**OPTIONS).to_dict()
    if data:
        batch = db.batch()
        for i in range(data["parts"]):
            batch.delete(ref.collection("image").document(str(i)))
        batch.delete(ref)
        batch.commit(**OPTIONS)


def marker(db: Client, uid: str) -> DocumentReference:
    return db.collection("tallaGuests").document(uid)


def touch(db: Client, uid: str) -> None:
    ref = marker(db, uid)
    stamp = int(time.time())
    data = ref.get(**OPTIONS).to_dict() or {}
    if data and stamp - data["seen"] > GUEST_DAYS * 86400:
        raise HTTPException(401, "Guest access expired. Sign in again.")
    if stamp - data.get("seen", 0) > 3600:
        ref.set({"seen": stamp}, **OPTIONS)


def pending(db: Client, uid: str) -> bool:
    return db.collection("tallaErasing").document(uid).get(**OPTIONS).exists


def erase(db: Client, uid: str) -> None:
    bag = db.collection("tallaShopping").document(digest(uid))
    state = (bag.get(**OPTIONS).to_dict() or {}).get("state", {})
    if state and state.get("uid") != uid:
        raise HTTPException(409, "Unable to verify bag ownership.")
    if state.get("status") in PENDING:
        raise HTTPException(409, "Check the pending Shopify order status in your bag before deleting your account.")
    # Commit intent before removing any records. A failed attempt is safe to
    # resume even after this worker restarts. Never submit or replay an order.
    intent = db.collection("tallaErasing").document(uid)
    intent.set({"started": int(time.time())}, **OPTIONS)
    for saved in looks(db, uid).stream(**OPTIONS):
        remove(db, saved.reference)
    for order in bag.collection("orders").stream(**OPTIONS):
        order.reference.delete(**OPTIONS)
    bag.delete(**OPTIONS)
    user = db.collection("users").document(uid)
    user.collection("profiles").document("current").delete(**OPTIONS)
    user.delete(**OPTIONS)
    try:
        auth.delete_user(uid)
    except auth.UserNotFoundError:
        pass
    # If Auth already succeeded, a transient failure here must not ask the
    # former user to authenticate again. The next sweep can finish cleanup.
    try:
        marker(db, uid).delete(**OPTIONS)
        intent.delete(**OPTIONS)
    except Exception:
        logging.warning("deletion_marker_cleanup_deferred")


def sweep(db: Client, *, resume: bool = True) -> None:
    cutoff = int(time.time()) - GUEST_DAYS * 86400
    try:
        intents = db.collection("tallaErasing").where(
            filter=FieldFilter("started", "<", int(time.time()) - 3600)).limit(10)
        for intent in intents.stream(**OPTIONS) if resume else ():
            try:
                erase(db, intent.id)
            except Exception:
                logging.warning("account_cleanup_deferred")
        for doc in db.collection("tallaGuests").where(filter=FieldFilter("seen", "<", cutoff)).limit(10).stream(**OPTIONS):
            try:
                user = auth.get_user(doc.id)
                if user.provider_data or user.email or user.phone_number:
                    doc.reference.delete(**OPTIONS)
                    continue
                if (doc.reference.get(**OPTIONS).to_dict() or {}).get("seen", cutoff) < cutoff:
                    erase(db, doc.id)
            except auth.UserNotFoundError:
                erase(db, doc.id)
            except Exception:
                logging.warning("guest_cleanup_deferred")
    except Exception:
        logging.warning("guest_scan_deferred")


def schedule(tasks: BackgroundTasks, db: Client) -> None:
    global next_sweep
    if time.monotonic() >= next_sweep:
        next_sweep = time.monotonic() + 3600
        tasks.add_task(sweep, db)


def routes(principal: Callable, db: Client, sessions: dict, replies: dict) -> APIRouter:
    router = APIRouter(prefix="/v1")

    @router.post("/looks")
    async def save(body: Save, uid: str = Depends(principal)) -> dict:
        names, image = selection(sessions.get(body.sessionId), uid, body)
        key = digest([body.outfitId, body.version, body.rank, body.asset])[:32]
        await asyncio.to_thread(persist, db, uid, names, image, key)
        return {"id": key}

    @router.get("/looks")
    def listing(uid: str = Depends(principal)) -> list[dict]:
        return [dict(id=s.id, **s.to_dict()) for s in looks(db, uid).order_by("saved").stream(**OPTIONS)]

    @router.get("/looks/{key}")
    def read(key: UUID, uid: str = Depends(principal)) -> Response:
        ref = looks(db, uid).document(key.hex)
        parts = (ref.get(**OPTIONS).to_dict() or {}).get("parts")
        if not parts:
            raise HTTPException(404, "Saved image unavailable.")
        data = b"".join(ref.collection("image").document(str(i)).get(**OPTIONS).to_dict()["jpeg"]
                        for i in range(parts))
        return Response(data, media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})

    @router.delete("/looks/{key}")
    def delete(key: UUID, uid: str = Depends(principal)) -> Response:
        remove(db, looks(db, uid).document(key.hex))
        return Response(status_code=204)

    @router.delete("/profile")
    @router.delete("/account")
    async def forget(request: Request, uid: str = Depends(principal)) -> Response:
        account = request.url.path.endswith("/account")
        if account and not request.state.guest and time.time() - request.state.auth_time > 300:
            raise HTTPException(403, "Sign out and sign back in before deleting your account.")
        for sid, session in list(sessions.items()):
            if session.uid == uid:
                session.preview.clear()
                del sessions[sid]
        for index in list(replies):
            if index[0] == uid:
                del replies[index]
        if account:
            try:
                await asyncio.to_thread(erase, db, uid)
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(503, "Deletion could not be confirmed. Retry Delete account or contact the organizer.") from None
        else:
            ref = db.collection("users").document(uid).collection("profiles").document("current")
            await asyncio.to_thread(ref.delete, **OPTIONS)
        return Response(status_code=204)

    return router
