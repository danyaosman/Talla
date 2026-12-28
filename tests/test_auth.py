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
