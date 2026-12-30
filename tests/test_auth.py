from fastapi.testclient import TestClient
from talla.main import app

client = TestClient(app)


def test_local_auth_boundary():
    assert client.get("/health").json()["mode"] == "mock"
    for headers in ({}, {"Authorization": "Bearer invalid"}):
        assert client.get("/v1/me", headers=headers).status_code == 401
    assert client.get("/health", headers={"Host": "external.invalid"}).status_code == 400


def test_approved_password_only(monkeypatch):
    from talla import main

    def verify(token, *, app, check_revoked):
        assert check_revoked
        uid, provider = token.split(":")
        return {"uid": uid, "exp": 4102444800, "firebase": {"sign_in_provider": provider}}

    monkeypatch.setattr(main.auth, "verify_id_token", verify)
    monkeypatch.setattr(main, "approved", {"member"})
    for token, status in [("member:password", 200), ("other:password", 401), ("member:anonymous", 401)]:
        assert client.get("/v1/me", headers={"Authorization": "Bearer " + token}).status_code == status


def test_hosted_boundary(monkeypatch):
    import pytest
    from talla import identity

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    with pytest.raises(RuntimeError):
        identity.production()
    for key in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST"):
        monkeypatch.delenv(key, raising=False)
    for value in ("", "*"):
        monkeypatch.setenv("TALLA_APPROVED_UIDS", value)
        with pytest.raises(RuntimeError):
            identity.approved_users()


def test_account_requires_recent_sign_in(monkeypatch):
    from time import time
    from uuid import uuid4
    from talla import identity, main, privacy

    assert not identity.production() and main.profiles.db.project == "demo-talla"
    uid = uuid4().hex
    deleted = []
    claims = {"uid": uid, "exp": 4102444800, "auth_time": 1, "firebase": {"sign_in_provider": "password"}}
    monkeypatch.setattr(main.auth, "verify_id_token", lambda *args, **kw: claims)
    monkeypatch.setattr(main.auth, "delete_user", deleted.append)
    monkeypatch.setattr(main, "approved", {uid})
    headers = {"Authorization": "Bearer mock"}
    assert client.delete("/v1/account").status_code == 401
    assert client.delete("/v1/account", headers=headers).status_code == 403
    assert not deleted
    claims["auth_time"] = int(time())
    privacy.persist(main.profiles.db, uid, ["Synthetic"], b"", uid)
    assert client.delete("/v1/account", headers=headers).status_code == 204
    assert deleted == [uid]
    assert not privacy.looks(main.profiles.db, uid).document(uid).get().exists


def test_partial_deletion_retries_without_reopening_writes(monkeypatch):
    from time import time
    from uuid import uuid4
    from talla import identity, main, privacy

    db = main.profiles.db
    assert not identity.production() and db.project == "demo-talla"
    uid = uuid4().hex
    claims = {"uid": uid, "exp": 4102444800, "auth_time": int(time()), "firebase": {"sign_in_provider": "password"}}
    monkeypatch.setattr(main.auth, "verify_id_token", lambda *args, **kw: claims)
    monkeypatch.setattr(main, "approved", {uid})
    headers = {"Authorization": "Bearer mock"}
    bag = db.collection("tallaShopping").document(privacy.digest(uid))
    bag.set({"state": {"uid": uid, "status": "unknown"}})
    assert client.delete("/v1/account", headers=headers).status_code == 409
    assert not privacy.pending(db, uid) and bag.get().exists
    bag.set({"state": {"uid": uid, "status": "completed"}})
    attempts = []

    def fail_once(owner):
        attempts.append(owner)
        if len(attempts) == 1:
            raise TimeoutError("sensitive diagnostic")

    monkeypatch.setattr(main.auth, "delete_user", fail_once)
    failed = client.delete("/v1/account", headers=headers)
    assert failed.status_code == 503 and "sensitive" not in failed.text
    assert privacy.pending(db, uid) and not bag.get().exists
    assert client.put("/v1/profile", headers=headers, json={}).status_code == 409
    assert client.delete("/v1/account", headers=headers).status_code == 204
    assert attempts == [uid, uid] and not privacy.pending(db, uid)
