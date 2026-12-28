"""Hosted dispatch reservations. Counters survive restarts and revision overlap."""
import asyncio
import hashlib
import os
from uuid import uuid4
from contextvars import ContextVar
from datetime import UTC, datetime

from fastapi import HTTPException
from google.cloud import firestore

from .identity import production

actor: ContextVar[tuple[str, str | None] | None] = ContextVar("actor", default=None)


def limit(name: str, default: int) -> int:
    value = int(os.getenv("TALLA_" + name, str(default)))
    if value < 0:
        raise RuntimeError("Negative limit")
    return value


SECONDS = limit("CALL_SECONDS", 600)
CAPACITY = limit("CONCURRENT_CALLS", 1)
LIMITS = {kind: (limit(kind + "_USER", user), limit(kind + "_GLOBAL", total))
          for kind, user, total in (("CALL", 3, 20), ("TRYON", 3, 20), ("DIRECTOR", 15, 100))}


def require_verified() -> None:
    if (production() or os.getenv("MODEL_MODE") == "real") and not actor.get():
        raise HTTPException(403, "Verify your email and sign in again before using AI.")


def allocate(day: dict, leases: dict, kind: str, user: str, request: str, now: float) -> None:
    used = day.setdefault(kind, {})
    keys = used.setdefault(user, [])
    if request in keys:
        raise HTTPException(409, "AI request already reserved.")
    personal, total = LIMITS[kind]
    if len(keys) >= personal or sum(map(len, used.values())) >= total:
        raise HTTPException(429, "Daily AI allowance exhausted.")
    if kind == "CALL":
        for key in list(leases):
            if leases[key]["until"] <= now:
                del leases[key]
        if not SECONDS or len(leases) >= CAPACITY or user in leases:
            raise HTTPException(429, "Live capacity reached.")
        leases[user] = dict(until=now + SECONDS + 30, request=request)
    keys.append(request)


def update(kind: str, user: str, request: str, release: bool) -> None:
    from .shop_catalog import database
    db = database()
    collection = db.collection("aiUsage")
    active = collection.document("live")

    @firestore.transactional
    def commit(tx: firestore.Transaction) -> None:
        now = datetime.now(UTC)
        leases = (active.get(transaction=tx).to_dict() or {}) if kind == "CALL" else {}
        if release:
            if leases.get(user, {}).get("request") == request:
                del leases[user]
                tx.set(active, leases)
            return
        ref = collection.document(now.date().isoformat())
        counts = ref.get(transaction=tx).to_dict() or {}
        allocate(counts, leases, kind, user, request, now.timestamp())
        tx.set(ref, counts)
        if kind == "CALL":
            tx.set(active, leases)

    commit(db.transaction())


async def reserve(kind: str, key: str = "", *, release: bool = False) -> None:
    require_verified()
    if not production():
        return
    if not release and not all(LIMITS[kind]):
        raise HTTPException(429, "This AI operation is disabled.")
    account = actor.get()
    assert account
    uid, header = account
    value = key or (uuid4().hex if header is None else header)
    if not value or len(value) > 128:
        raise HTTPException(400, "Supply an Idempotency-Key.")
    try:
        await asyncio.to_thread(update, kind, hashlib.sha256(uid.encode()).hexdigest(),
                                hashlib.sha256(value.encode()).hexdigest(), release)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "AI allowance unavailable.") from None
