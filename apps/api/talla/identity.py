"""Deployment boundaries shared by Firebase Auth and Firestore."""
import os
import re


def production() -> bool:
    mode = os.getenv("APP_ENV", "development")
    if mode == "production":
        if any(k in os.environ for k in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST", "STORAGE_EMULATOR_HOST", "GOOGLE_APPLICATION_CREDENTIALS")):
            raise RuntimeError("Remove emulator settings in production")
        return True
    if mode not in ("development", "test") or os.getenv("K_SERVICE"):
        raise RuntimeError("Set APP_ENV=production for hosted access")
    return False


def project_id() -> str:
    if not production():
        return "demo-talla"
    project = os.environ["FIREBASE_PROJECT_ID"]
    if project.startswith("demo-") or not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project):
        raise RuntimeError("Invalid Firebase project")
    return project


def origin(key: str) -> str:
    value = os.environ[key]
    if not re.fullmatch(r"https://[a-z0-9-]+(?:[.][a-z0-9-]+)+", value):
        raise RuntimeError(f"Expected HTTPS origin in {key}")
    return value


def access_mode() -> str:
    mode = os.getenv("TALLA_ACCESS_MODE", "private")
    if mode not in ("private", "authenticated"):
        raise RuntimeError("Invalid TALLA_ACCESS_MODE")
    return mode


def approved_users() -> frozenset[str]:
    if access_mode() == "authenticated":
        return frozenset()
    values = os.getenv("TALLA_APPROVED_UIDS", "").split(",")
    users = frozenset(v.strip() for v in values if v.strip())
    if (production() and not users) or any(not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", uid) for uid in users):
        raise RuntimeError("Set TALLA_APPROVED_UIDS to exact Firebase console UIDs")
    return users
