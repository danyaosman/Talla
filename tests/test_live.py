import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from talla.main import app, principal, ORIGIN


@pytest.fixture
def client():
    app.dependency_overrides[principal] = lambda: "owner"
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_consent_and_one_use(client):
    body = dict(locale="en", timezone="Asia/Dubai", mode="mixed")
    from uuid import uuid4
    headers = {"Idempotency-Key": str(uuid4())}
    start = client.post("/v1/sessions", json=body, headers=headers).json()
    assert client.post("/v1/sessions", json=body, headers=headers).json() == start
    sid = start["sessionId"]
    path = "/v1/sessions/" + sid
    assert client.post(path + "/tickets", headers=headers).status_code == 403
    consent = client.post("/v1/consents", headers=headers, json=dict(
        sessionId=sid, scope="live", provider="mock", policyVersion="local-1"
    )).json()["consentId"]
    app.dependency_overrides[principal] = lambda: "stranger"
    assert client.post(path + "/tickets", headers=headers).status_code == 404
    app.dependency_overrides[principal] = lambda: "owner"
    ticket = client.post(path + "/tickets", headers=headers).json()["ticket"]
    msg = {"type": "auth", "ticket": ticket, "liveConsentId": consent}
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(path + "/live"):
            pass
    with client.websocket_connect(path + "/live", headers={"Origin": ORIGIN}) as ws:
        ws.send_json(msg)
        assert ws.receive_json()["type"] == "session.started"
        with client.websocket_connect(path + "/live", headers={"Origin": ORIGIN}) as other:
            other.send_json(msg)
            with pytest.raises(WebSocketDisconnect):
                other.receive_json()
        assert client.delete("/v1/consents/" + consent).status_code == 204
        ws.send_json({"type": "ping"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_media_rejected_before_enabling_and_expired_ticket(client, monkeypatch):
    from datetime import timedelta
    from uuid import uuid4
    from talla import live

    headers = {"Idempotency-Key": str(uuid4())}
    sid = client.post("/v1/sessions", headers=headers, json=dict(
        locale="en", timezone="Asia/Dubai", mode="mixed")).json()["sessionId"]
    path = "/v1/sessions/" + sid
    cid = client.post("/v1/consents", headers=headers, json=dict(
        sessionId=sid, scope="live", provider="mock", policyVersion="local-1"
    )).json()["consentId"]
    for expired in (False, True):
        ticket = client.post(path + "/tickets", headers={
            "Idempotency-Key": str(uuid4())}).json()["ticket"]
        if expired:
            later = live.now() + timedelta(seconds=31)
            monkeypatch.setattr(live, "now", lambda: later)
        with client.websocket_connect(path + "/live", headers={"Origin": ORIGIN}) as ws:
            ws.send_json({"type": "auth", "ticket": ticket, "liveConsentId": cid})
            if not expired:
                assert ws.receive_json()["type"] == "session.started"
                ws.send_bytes(b"\x01" + bytes(640))
            with pytest.raises(WebSocketDisconnect) as rejected:
                ws.receive_json()
            assert rejected.value.code == 1008
