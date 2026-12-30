import pytest
import os
from fastapi import HTTPException
from talla import allowance, identity


def test_limits(monkeypatch):
    monkeypatch.setattr(allowance, "CAPACITY", 1)
    monkeypatch.setattr(allowance, "SECONDS", 600)
    monkeypatch.setattr(allowance, "LIMITS", {"TRYON": (1, 2), "CALL": (3, 20)})
    day, leases = {}, {}
    allowance.allocate(day, leases, "CALL", "a", "k", 0)
    with pytest.raises(HTTPException) as duplicate:
        allowance.allocate(day, leases, "CALL", "a", "k", 1)
    assert duplicate.value.status_code == 409
    with pytest.raises(HTTPException):
        allowance.allocate({}, leases, "CALL", "b", "k", 1)
    allowance.allocate(day, leases, "CALL", "b", "k", 631)
    for uid in ("a", "b"):
        allowance.allocate(day, leases, "TRYON", uid, "1", 0)
        with pytest.raises(HTTPException):
            allowance.allocate(day, leases, "TRYON", uid, "2", 0)
    with pytest.raises(HTTPException):
        allowance.allocate(day, leases, "TRYON", "c", "1", 0)


def test_open_mode(monkeypatch):
    from talla import main
    monkeypatch.setenv("TALLA_ACCESS_MODE", "authenticated")
    assert not identity.approved_users()
    monkeypatch.delenv("TALLA_REQUIRE_VERIFIED_EMAIL", raising=False)
    monkeypatch.setattr(main, "provider", "gemini")
    claims = dict(uid="new", exp=4102444800)
    monkeypatch.setattr(main.auth, "verify_id_token", lambda *args, **kw: claims)
    assert main.verify_token("token")[0] == "new"
    with pytest.raises(ValueError):
        main.verify_access("token")
    monkeypatch.setenv("TALLA_REQUIRE_VERIFIED_EMAIL", "false")
    assert main.verify_access("token")[0] == "new"
    monkeypatch.delenv("TALLA_REQUIRE_VERIFIED_EMAIL")
    claims["email_verified"] = True
    assert main.verify_access("token")[0] == "new"
    monkeypatch.setenv("TALLA_ACCESS_MODE", "invalid")
    with pytest.raises(RuntimeError):
        identity.access_mode()


def test_hosted_startup():
    import subprocess
    import sys
    env = dict(os.environ, PYTHONPATH="apps/api", APP_ENV="production", TALLA_REQUIRE_VERIFIED_EMAIL="true",
               FIREBASE_PROJECT_ID="test-hosted", TALLA_BUCKET="test-private",
               TALLA_ACCESS_MODE="authenticated", TALLA_WEB_ORIGIN="https://web.example.com",
               TALLA_API_ORIGIN="https://api.example.com", TALLA_PERSONAL="1",
               CATALOG_LIVE="manual", MODEL_MODE="real", ALLOW_MANUAL_MEDIA="approved",
               VTO_PROVIDER="gemini", GEMINI_API_KEY="dummy-test")
    for key in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST",
                "STORAGE_EMULATOR_HOST", "GOOGLE_APPLICATION_CREDENTIALS"):
        env.pop(key, None)
    subprocess.run([sys.executable, "-c", """
from unittest.mock import patch
from fastapi.testclient import TestClient
with patch('google.cloud.firestore.Client') as firestore, patch('google.cloud.storage.Client'):
    # Active account with no pending erasure document.
    firestore.return_value.collection.return_value.document.return_value.get.return_value.exists = False
    from talla.main import app
    client = TestClient(app, base_url='https://api.example.com')
    assert client.get('/health').json() == {'status':'ok'}
    assert client.get('/v1/me').status_code == 401
    headers = {'Authorization':'Bearer test'}
    with patch('firebase_admin.auth.verify_id_token', return_value=dict(uid='new', exp=4102444800)):
        assert client.get('/v1/me', headers=headers).status_code == 200
        result = client.post('/v1/outfits/recommend', headers=headers, json={'prompt':'Men casual separates'})
        assert result.status_code == 403, result.status_code
        import os
        os.environ["TALLA_REQUIRE_VERIFIED_EMAIL"] = "false"
        with patch("talla.main.profiles.get", side_effect=lambda uid, default: default), patch("talla.allowance.LIMITS", {"DIRECTOR": (15, 0)}):
            result = client.post('/v1/outfits/recommend', headers=headers, json={'prompt':'Men casual separates'})
            assert result.status_code == 429, result.status_code
"""], env=env, check=True, timeout=90)


@pytest.mark.skipif(os.getenv("TALLA_QUOTA_CHECK") != "1", reason="Requires disposable emulator")
def test_transaction_race():
    from concurrent.futures import ThreadPoolExecutor
    from uuid import uuid4
    from talla.shop_catalog import database
    assert not identity.production()
    assert database().project == "demo-talla"
    assert os.environ["FIRESTORE_EMULATOR_HOST"] == "127.0.0.1:8086"
    uid = uuid4().hex

    def attempt(key: str) -> int:
        try:
            allowance.update("CALL", uid, key, False)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, ["same", "same"])) == [200, 409]
    assert attempt("next") == 429
    allowance.update("CALL", uid, "same", True)
    assert attempt("next") == 200
    allowance.update("CALL", uid, "next", True)
