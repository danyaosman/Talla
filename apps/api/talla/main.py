"""Loopback-only development API. No production provider or media access."""
import os
from uuid import uuid4

from .live import routes

import firebase_admin
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware

ORIGIN = "http://127.0.0.1:3000"
if (os.getenv("APP_ENV", "development") not in ("development", "test")
        or os.getenv("MODEL_MODE", "mock") != "mock"
        or os.environ.setdefault("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099") != "127.0.0.1:9099"):
    raise RuntimeError("Day 2 supports local emulators and mock media only")

firebase = firebase_admin.initialize_app(options={"projectId": "demo-talla", "httpTimeout": 5})
app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "testserver"])
app.add_middleware(CORSMiddleware, allow_origins=[ORIGIN],
                   allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Authorization", "Content-Type", "Idempotency-Key"])


@app.exception_handler(HTTPException)
async def error(_: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse({"code": str(exc.status_code), "safeMessage": exc.detail,
                         "requestId": uuid4().hex, "retryable": exc.status_code >= 500},
                        status_code=exc.status_code, headers=exc.headers)


def principal(token: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))) -> str:
    if token:
        try:
            claims = auth.verify_id_token(token.credentials, app=firebase, check_revoked=True)
            return claims["uid"]
        except (ValueError, FirebaseError, KeyError):
            pass
    raise HTTPException(401, "Sign in again")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": "mock"}


@app.get("/v1/me")
def me(uid: str = Depends(principal)) -> dict:
    return {"profile": {"uid": uid}, "revision": 0, "usage": {}}


app.include_router(routes(principal, ORIGIN))
