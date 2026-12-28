"""Private Studio API."""
import asyncio
from . import identity, allowance
import logging
import os
from uuid import uuid4

from .live import routes
from .studio import studio_routes
from .preferences import ProfileStore
from .shop_catalog import database

import firebase_admin
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware

ORIGIN = "http://127.0.0.1:3011" if os.getenv("TALLA_LAB") == "1" else "http://127.0.0.1:3000"
if os.getenv("STUDIO_TEST") == "1":
    ORIGIN = "http://127.0.0.1:3012"
if os.getenv("STUDIO_PREVIEW") == "1":
    ORIGIN = "http://127.0.0.1:3014"
hosted = identity.production()
approved = identity.approved_users()
if not hosted and os.environ.setdefault("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099") != "127.0.0.1:9099":
    raise RuntimeError("Use the local Auth emulator")
if not approved and identity.access_mode() == "private":
    logging.warning("No TALLA_APPROVED_UIDS configured. All access denied.")

from . import lab

transport = None
provider = "mock"
if hosted and (lab.mode() != "real" or not lab.personal() or os.getenv("CATALOG_LIVE") != "manual"):
    raise RuntimeError("Hosted Studio requires real providers")
if lab.mode() == "real":
    if not hosted and os.getenv("TALLA_LAB") != "1":
        raise RuntimeError("Real testing requires isolated lab mode")
    lab.key()
    from .gemini_stream import bridge
    transport = bridge
    provider = "gemini"

manual = provider == "gemini" and os.getenv("CATALOG_LIVE") == "manual"
if manual:
    if os.getenv("ALLOW_MANUAL_MEDIA") != "approved":
        raise RuntimeError("Manual media disabled")
    ORIGIN = "http://127.0.0.1:3013"

director = None
if lab.personal():
    if not manual or os.getenv("VTO_PROVIDER") != "gemini":
        raise RuntimeError("Personal Studio requires Gemini for all providers")
    from .catalog_director import Gemini
    from .personal_catalog import urls, bucket
    urls()
    if hosted:
        bucket()
    ORIGIN = "http://127.0.0.1:3014"
    director = Gemini(model=lab.MODELS["REASONING_MODEL"], client=lab.client(), use_interactions_api=False)

hosts = ["127.0.0.1", "testserver"]
if hosted:
    ORIGIN = identity.origin("TALLA_WEB_ORIGIN")
    hosts = [identity.origin("TALLA_API_ORIGIN").removeprefix("https://")]

firebase = firebase_admin.initialize_app(options={"projectId": identity.project_id(), "httpTimeout": 5})
app = FastAPI(openapi_url=None if hosted else "/openapi.json")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
app.add_middleware(CORSMiddleware, allow_origins=[ORIGIN],
                   allow_methods=["GET", "POST", "PUT", "DELETE"],
                   allow_headers=["Upload-Consent-Id", "Authorization", "Content-Type", "Idempotency-Key"])


@app.exception_handler(HTTPException)
async def error(request: Request, exc: HTTPException) -> JSONResponse:
    request_id = uuid4().hex
    logging.getLogger(__name__).warning("request=%s route=%s status=%d error=%s",
        request_id, getattr(request.scope.get("route"), "path", "unknown"),
        exc.status_code, type(exc).__name__)
    return JSONResponse({"code": str(exc.status_code), "safeMessage": exc.detail,
                         "requestId": request_id, "retryable": exc.status_code >= 500},
                        status_code=exc.status_code, headers=exc.headers)


def verify_token(raw: str) -> tuple[str, int, bool]:
    if not isinstance(raw, str) or not raw or len(raw) > 8192:
        raise ValueError("Invalid token")
    try:
        claims = auth.verify_id_token(raw, app=firebase, check_revoked=True)
        uid = claims["uid"]
        if not uid or "/" in uid or uid in (".", ".."):
            raise ValueError("Invalid UID")
        if identity.access_mode() == "authenticated" or (
                uid in approved and claims.get("firebase", {}).get("sign_in_provider") == "password"):
            return uid, int(claims["exp"]), claims.get("email_verified") is True
    except (ValueError, FirebaseError, KeyError, TypeError):
        pass
    raise ValueError("Access denied")


def ai_allowed(verified: bool) -> bool:
    return verified or os.getenv("TALLA_REQUIRE_VERIFIED_EMAIL") == "false"


def verify_access(raw: str) -> tuple[str, int]:
    uid, expiry, verified = verify_token(raw)
    if provider == "gemini" and not ai_allowed(verified):
        raise ValueError("Verify email")
    return uid, expiry


async def principal(request: Request, token: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))) -> str:
    if token:
        try:
            uid, _, verified = await asyncio.to_thread(verify_token, token.credentials)
            allowance.actor.set((uid, request.headers.get("Idempotency-Key", "")) if ai_allowed(verified) else None)
            return uid
        except ValueError:
            pass
    raise HTTPException(401, "Sign in again")


@app.get("/health")
def health() -> dict:
    if hosted:
        return {"status": "ok"}
    return {"status": "ok", "mode": lab.mode(), "models": lab.MODELS if director else {}, "personal":lab.personal()}


@app.get("/v1/me")
def me(uid: str = Depends(principal)) -> dict:
    return {"profile": {"uid": uid}, "revision": 0, "usage": {}, "provider": provider, "manual": manual,
            "personal":lab.personal(), "spent": not lab.personal() and manual and (lab.OUT / "manual-live-0.reserved").exists()}


profiles = ProfileStore(database())


sessions: dict = {}
if lab.personal():
    from . import shopping
    app.include_router(shopping.routes(principal,sessions,director))
app.include_router(routes(principal, ORIGIN, provider, transport, profiles, verify_access=verify_access, model=director,manual=manual,sessions=sessions))
app.include_router(studio_routes(principal, model=director, profiles=profiles,sessions=sessions))
