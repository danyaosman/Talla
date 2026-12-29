import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from talla.main import app, principal, ORIGIN


@pytest.fixture
def client(monkeypatch):
    from talla import main
    monkeypatch.setattr(main, "approved", {"owner", "other"})
    monkeypatch.setattr(main.auth, "verify_id_token", lambda token, **kwargs: {
        "uid": token, "exp": 4102444800, "firebase": {"sign_in_provider": "password"}})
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
    msg = {"type": "auth", "idToken": "owner", "ticket": ticket, "liveConsentId": consent}
    with client.websocket_connect(path + "/live", headers={"Origin": ORIGIN}) as stale:
        stale.send_json({**msg, "lookVersion": 1})
        with pytest.raises(WebSocketDisconnect) as closed:
            stale.receive_json()
        assert closed.value.code == 1008
    for token in ("", "other", "unapproved"):
        with client.websocket_connect(path + "/live", headers={"Origin": ORIGIN}) as ws:
            ws.send_json({**msg, "idToken": token})
            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()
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
        ws.send_json({"type":"style.sample", "turnId":"first"})
        events = [ws.receive_json() for _ in range(10)]
        ready = next(e for e in events if e["type"] == "outfit.ready")
        assert ready["turnId"] == "first" and ready["runId"]
        assert ready["payload"]["outfits"][0]["total_minor"] < 50000
        assert events[-1]["type"] == "turn.completed"
        assert ws.receive_json()["type"] == "caption.delta"
        ws.send_json({"type":"style.sample", "turnId":"first"})
        ws.send_json({"type":"ping"})
        assert ws.receive_json()["type"] == "pong"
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
            ws.send_json({"type": "auth", "idToken": "owner", "ticket": ticket, "liveConsentId": cid})
            if not expired:
                assert ws.receive_json()["type"] == "session.started"
                ws.send_bytes(b"\x01" + bytes(640))
            with pytest.raises(WebSocketDisconnect) as rejected:
                ws.receive_json()
            assert rejected.value.code == 1008


def test_authenticated_adk_turn(client):
    from uuid import uuid4
    headers = {"Idempotency-Key": str(uuid4())}
    sid = client.post("/v1/sessions", headers=headers, json=dict(
        locale="en", timezone="Asia/Dubai", mode="mixed")).json()["sessionId"]
    path = "/v1/sessions/" + sid
    body = dict(turnId="request", text="Men dinner with shoes under AED 500", baseVersion=None)
    response = client.post(path+"/turns", json=body, headers=headers)
    assert response.status_code == 202
    assert client.post(path+"/turns", json=body, headers=headers).json() == response.json()
    snap = client.get(path).json()["snapshot"]
    assert snap["lastTurn"]["runId"] == response.json()["runId"]
    assert snap["version"] == 1 and snap["currentLook"]["mode"] == "mock"
    assert snap["currentLook"]["outfits"][0]["total_minor"] == 36800
    headers["Idempotency-Key"] = str(uuid4())
    body.update(turnId="next", text="Men dinner with shoes under AED 1")
    assert client.post(path+"/turns", json=body, headers=headers).status_code == 409
    body.update(baseVersion=1)
    assert client.post(path+"/turns", json=body, headers=headers).status_code == 202
    snap = client.get(path).json()["snapshot"]
    assert snap["lastTurn"]["result"]["status"] == "unsatisfiable"
    assert snap["currentLook"]["version"] == 1
    app.dependency_overrides[principal] = lambda: "stranger"
    assert client.get(path).status_code == 404
    assert client.post(path+"/turns", json=body, headers=headers).status_code == 404


def test_manual_consent_rejects_synthetic_scope():
    from fastapi import FastAPI
    from talla.live import routes
    server = FastAPI()
    server.include_router(routes(lambda:"owner", ORIGIN, "gemini", verify_access=lambda _: ("owner", 4102444800), manual=True))
    with TestClient(server) as client:
        headers = {"Idempotency-Key":"manual"}
        sid = client.post("/v1/sessions", headers=headers, json=dict(
            locale="en", timezone="Asia/Dubai", mode="mixed")).json()["sessionId"]
        consent = dict(sessionId=sid, scope="live", provider="gemini", policyVersion="local-1")
        assert client.post("/v1/consents",headers=headers,json=consent).status_code == 403
        consent["policyVersion"] = "manual-1"
        assert client.post("/v1/consents",headers=headers,json=consent).status_code == 403
        consent["microphone"] = True
        assert client.post("/v1/consents",headers=headers,json=consent).status_code == 201
