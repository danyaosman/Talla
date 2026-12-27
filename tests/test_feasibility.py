import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from talla import lab, experiments as exp


@pytest.fixture
def local(monkeypatch, tmp_path):
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    monkeypatch.setattr(lab, "OUT", tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("MODEL_MODE", "real")
    monkeypatch.setenv("ALLOW_SYNTHETIC_PROBES", "yes")
    return tmp_path


def test_config(local, monkeypatch):
    with pytest.raises(RuntimeError, match="credential"):
        lab.key()
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    assert lab.key() == "fake"
    monkeypatch.setenv("MODEL_MODE", "mock")
    with pytest.raises(RuntimeError):
        lab.key()
    monkeypatch.setenv("MODEL_MODE", "invalid")
    with pytest.raises(ValueError):
        lab.mode()


@pytest.mark.parametrize("code", [401, 429, 403, None])
def test_dispatch_failure(local, monkeypatch, code):
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    err = Exception() if code else TimeoutError()
    err.code = code
    send = AsyncMock(side_effect=err)
    api = SimpleNamespace(models=SimpleNamespace(generate_content=send))
    with pytest.raises(type(err)):
        asyncio.run(exp.edit(api, 0, exp.references()))
    assert lab.failure(err) == {None:"timeout", 429:"rate_limited"}.get(code, "credential_or_request_rejected")
    with pytest.raises(FileExistsError):
        asyncio.run(exp.edit(api, 0, exp.references()))
    assert send.await_count == 1
    with pytest.raises(RuntimeError):
        lab.reserve("image", 3)
    with pytest.raises(ValueError):
        exp.save_image(SimpleNamespace(parts=[]), local / "failed.png")


class FixtureModel(BaseLlm):
    model: str = "fixture"
    calls: int = 0

    async def generate_content_async(self, llm_request, stream=False):
        self.calls += 1
        if self.calls == 1:
            part = types.Part.from_function_call(name="search_catalog", args={"size":"M"})
        else:
            part = types.Part.from_text(text='{"dress":"rose","shoes":"gold"}')
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def test_adk():
    model = FixtureModel()
    assert asyncio.run(exp.director(model, lambda *a, **k: None)) == 43000
    assert model.calls == 2
    for dress, shoes in [("fake","gold"), ("silk","gold"), ("rose","pearl")]:
        with pytest.raises(ValueError):
            exp.validate(exp.Outfit(dress=dress, shoes=shoes), exp.ITEMS)



def test_live_tool_and_interrupt(local, monkeypatch):
    from contextlib import asynccontextmanager
    from talla import gemini_stream as live

    async def scenario():
        interrupted = asyncio.Event()
        sent = []

        async def receive():
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                function_calls=[types.FunctionCall(id="fixture", name="check_connection")]))
            yield types.LiveServerMessage(server_content=types.LiveServerContent(
                interrupted=True))
            await asyncio.sleep(10)

        async def send_json(event):
            sent.append(event)
            if event["type"] == "audio.end" and event["payload"]["interrupted"]:
                interrupted.set()

        async def end():
            await asyncio.wait_for(interrupted.wait(), 2)
            return {"type":"websocket.receive", "text":'{"type":"session.end"}'}

        session = SimpleNamespace(receive=receive, send_tool_response=AsyncMock())

        @asynccontextmanager
        async def connect(**kwargs):
            yield session

        @asynccontextmanager
        async def aio():
            yield SimpleNamespace(live=SimpleNamespace(connect=connect))

        monkeypatch.setenv("GEMINI_API_KEY", "fake")
        monkeypatch.setattr(lab, "client", lambda: SimpleNamespace(aio=aio()))
        monkeypatch.setattr(live, "fixtures", lambda: ([bytes(640)], b"jpeg"))
        ws = SimpleNamespace(receive=end, send_json=send_json, close=AsyncMock())
        await live.bridge(ws, "fixture", "generation", lambda: True)
        session.send_tool_response.assert_awaited_once()
        assert [e["type"] for e in sent] == ["session.started", "audio.end", "session.ended"]
        ws.close.assert_not_awaited()

    asyncio.run(scenario())


def test_offline_client_construction(local, monkeypatch):
    from google.adk.models import Gemini
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    with lab.client() as api:
        model = Gemini(model=lab.MODELS["REASONING_MODEL"], client=api, use_interactions_api=False)
        assert model.api_client is api



def test_redacted_quota_and_live_diagnostics():
    exc = Exception("private response body")
    exc.code = 429
    exc.message = "free_tier limit: 0"
    exc.details = {"error": {"details": [{"violations": [{"quotaId": "daily"}]}]}}
    info = lab.diagnostic(exc)
    assert info["zero_limit"] and info["quota"] == "daily"
    assert "private" not in str(info)
    handshake = Exception()
    handshake.response = SimpleNamespace(status_code=403)
    assert lab.diagnostic(handshake)["status"] == 403


def test_director_must_search():
    events = []
    model = FixtureModel(calls=1)
    with pytest.raises(ValueError, match="Missing catalog results"):
        asyncio.run(exp.director(model, lambda name, start, **data: events.append(name)))
    assert "selection_rejected" in events


@pytest.mark.parametrize("camera", [False,True])
def test_manual_bridge_scope_and_frames(local, monkeypatch, camera):
    import io
    from PIL import Image
    from contextlib import asynccontextmanager
    from talla import gemini_stream as live

    async def scenario():
        async def receive():
            await asyncio.sleep(10)
            yield types.LiveServerMessage()
        session = SimpleNamespace(receive=receive,send_realtime_input=AsyncMock())
        @asynccontextmanager
        async def connect(**kwargs):
            yield session
        @asynccontextmanager
        async def aio():
            yield SimpleNamespace(live=SimpleNamespace(connect=connect))

        monkeypatch.setenv("CATALOG_LIVE","manual")
        monkeypatch.setenv("ALLOW_MANUAL_MEDIA","approved")
        monkeypatch.setenv("GEMINI_API_KEY","fake")
        monkeypatch.setattr(lab,"client",lambda:SimpleNamespace(aio=aio()))
        buf = io.BytesIO()
        Image.new("RGB",(320,240)).save(buf,format="JPEG")
        messages = [
            {"text":'{"type":"media.set","payload":{"mic":true,"camera":true}}'},
            {"bytes":bytes([1])+bytes([8])*640},
            {"bytes":bytes([2])+buf.getvalue()},
            {"text":'{"type":"session.end"}'},
        ]
        for message in messages:
            message["type"] = "websocket.receive"
        ws = SimpleNamespace(state=SimpleNamespace(inputs=(True,camera)),
                             receive=AsyncMock(side_effect=messages),close=AsyncMock(),send_json=AsyncMock())
        await live.bridge(ws,"sid","generation",lambda:True)
        assert session.send_realtime_input.await_count == (2 if camera else 0)
        assert (local/"manual-live-0.reserved").exists()
        with pytest.raises(FileExistsError):
            lab.reserve("manual-live")
    asyncio.run(scenario())
