from fastapi.testclient import TestClient
from talla.main import app

client = TestClient(app)


def test_local_auth_boundary():
    assert client.get("/health").json()["mode"] == "mock"
    for headers in ({}, {"Authorization": "Bearer invalid"}):
        assert client.get("/v1/me", headers=headers).status_code == 401
    assert client.get("/health", headers={"Host": "external.invalid"}).status_code == 400
