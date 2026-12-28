"""Fixed, synthetic-only feasibility batch. Never loaded from the frontend."""
import json
import os
from pathlib import Path
from time import monotonic

from dotenv import dotenv_values
from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / ".feasibility"
MODELS = {"LIVE_MODEL": "gemini-live-1", "REASONING_MODEL": "gemini-3.1-flash-lite",
          "IMAGE_MODEL": "gemini-nano-banana-3"}
LIMITS = {"vto": 3, "manual-live": 1, "manual-adk": 1, "style-live": 1, "style-adk": 1, "live-path-probe": 1, "image": 3, "director": 1, "live": 1, "resume": 1, "catalog-smoke": 1, "catalog-smoke-topup": 2, "catalog-long": 1, "catalog-adk": 10}


def personal() -> bool:
    return os.getenv("TALLA_PERSONAL") == "1"


def mode() -> str:
    value = os.getenv("MODEL_MODE", "mock")
    if value not in ("mock", "real"):
        raise ValueError("Invalid MODEL_MODE")
    return value


def key() -> str:
    if mode() != "real" or (not personal() and os.getenv("ALLOW_SYNTHETIC_PROBES") != "yes"):
        raise RuntimeError("External probes disabled")
    for name, expected in MODELS.items():
        if os.getenv(name, expected) != expected:
            raise ValueError("Model outside approved batch")
    for name in ("LIVE_PROVIDER", "IMAGE_PROVIDER", "REASONING_PROVIDER"):
        if os.getenv(name, "gemini") != "gemini":
            raise ValueError("Gemini-only batch")
    token = (os.getenv("GEMINI_API_KEY") or dotenv_values(
        ROOT / ".env", interpolate=False).get("GEMINI_API_KEY") or "").strip()
    if not token or token in {"your_key_here", "..."}:
        raise RuntimeError("Missing Gemini credential")
    return token


def client() -> genai.Client:
    return genai.Client(api_key=key(), vertexai=False, http_options=types.HttpOptions(
        timeout=60000, retry_options=types.HttpRetryOptions(attempts=1)))


def reserve(kind: str, slot: int = 0) -> None:
    key()
    if not 0 <= slot < LIMITS[kind]:
        raise RuntimeError("Batch limit")
    OUT.mkdir(exist_ok=True)
    with (OUT / f"{kind}-{slot}.reserved").open("x") as file:
        file.write("Attempt reserved before dispatch. Never retry automatically.")


def failure(exc: Exception) -> str:
    code = getattr(exc, "code", None)
    if isinstance(exc, TimeoutError):
        return "timeout"
    if code == 429:
        return "rate_limited"
    if code in (400, 401, 403):
        return "credential_or_request_rejected"
    return type(exc).__name__


def record(name: str, start: float, **data) -> None:
    if os.getenv("APP_ENV") == "production":
        return
    OUT.mkdir(exist_ok=True)
    with (OUT / "results.jsonl").open("a", encoding="utf8") as log:
        log.write(json.dumps(dict(event=name, seconds=round(monotonic()-start, 3), **data))+"\n")


def diagnostic(exc: Exception) -> dict:
    """Record only status and quota identifiers. Never log request URLs or headers."""
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None) or getattr(exc, "code", None)
    result = {"reason": failure(exc), "status": status if isinstance(status, int) else None}
    details = getattr(exc, "details", None) or []
    if isinstance(details, dict):
        details = details.get("error", details).get("details", [])
    message = str(getattr(exc, "message", "")).lower()
    if status == 429:
        result["zero_limit"] = "limit: 0" in message
        result["free_tier"] = "free_tier" in message or "freetier" in message
    for detail in details:
        if isinstance(detail, dict):
            for violation in detail.get("violations", []):
                result["quota"] = violation.get("quotaId")
            if "retryDelay" in detail:
                result["retryDelay"] = detail["retryDelay"]
    return result
