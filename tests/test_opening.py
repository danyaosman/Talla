"""Offline checks for the real bridge with an in-memory Live session."""
import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

from google.genai import types

from talla import gemini_stream, lab
from talla.opening import CallOpening, OPENING_CUE
from talla.preferences import Profile


def test_concurrent_ready_and_user_first() -> None:
    async def scenario() -> None:
        session = SimpleNamespace(send_client_content=AsyncMock())
        call = CallOpening()
        await asyncio.gather(*(call.ready(session, speaking=False) for _ in range(5)))
        session.send_client_content.assert_awaited_once()
        reconnect = SimpleNamespace(send_client_content=AsyncMock())
        await call.ready(reconnect, speaking=False)
        user_first = CallOpening()
        await user_first.ready(reconnect, speaking=True)
        await user_first.ready(reconnect, speaking=False)
        reconnect.send_client_content.assert_not_awaited()
        await CallOpening().ready(reconnect, speaking=False)
        reconnect.send_client_content.assert_awaited_once()

    asyncio.run(scenario())


def test_live_opening_bridge(monkeypatch) -> None:
    monkeypatch.setenv("CATALOG_LIVE", "manual")
    monkeypatch.setenv("ALLOW_MANUAL_MEDIA", "approved")
    monkeypatch.setenv("TALLA_PERSONAL", "1")
    monkeypatch.setattr(lab, "record", lambda *args, **kwargs: None)

    async def scenario() -> None:
        inbound = asyncio.Queue()
        sent = []
        connected = asyncio.Event()
        cue = asyncio.Event()
        finished = asyncio.Event()
        opening = CallOpening()

        async def receive():
            await cue.wait()
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(
                function_calls=[types.FunctionCall(name="prepare_preview", id="blocked", args={})]))
            yield types.LiveServerMessage(server_content=types.LiveServerContent(
                input_transcription=types.Transcription(text=OPENING_CUE),
                output_transcription=types.Transcription(text="Mock caption"),
                model_turn=types.Content(role="model", parts=[types.Part.from_bytes(
                    data=b"pcm", mime_type="audio/pcm;rate=24000")])))
            yield types.LiveServerMessage(server_content=types.LiveServerContent(interrupted=True))
            await finished.wait()

        session = SimpleNamespace(receive=receive, send_tool_response=AsyncMock(),
                                  send_client_content=AsyncMock(side_effect=lambda **kwargs: cue.set()))

        @asynccontextmanager
        async def connect(*, model, config):
            assert model == lab.MODELS["LIVE_MODEL"]
            assert "minimalist" in config.system_instruction and "1234" not in config.system_instruction
            yield session

        @asynccontextmanager
        async def aio():
            yield SimpleNamespace(live=SimpleNamespace(connect=connect))

        monkeypatch.setattr(lab, "client", lambda: SimpleNamespace(aio=aio()))

        async def emit(event: dict) -> None:
            sent.append(event)
            if event["type"] == "session.started":
                connected.set()
            if event["type"] == "audio.end":
                await send("session.end")

        async def send(kind: str, **payload) -> None:
            await inbound.put({"type":"websocket.receive","text":json.dumps(dict(type=kind,payload=payload))})

        ws = SimpleNamespace(state=SimpleNamespace(inputs=(True, True), opening=opening,
                             profile=lambda: Profile(styles=["minimalist"], budget_aed=1234)),
                             send_json=emit, send_bytes=AsyncMock(), receive=inbound.get, close=AsyncMock())
        task = asyncio.create_task(gemini_stream.bridge(ws, "s", "g", lambda: True))
        await connected.wait()
        session.send_client_content.assert_not_awaited()
        await send("media.set", mic=True, camera=False)
        await send("media.set", mic=True, camera=False, playbackReady=True)
        await send("media.set", mic=False, camera=True, playbackReady=True)
        await task
        session.send_client_content.assert_awaited_once()
        kwargs = session.send_client_content.await_args.kwargs
        assert kwargs["turn_complete"] and kwargs["turns"].role == "user"
        assert kwargs["turns"].parts[0].text == OPENING_CUE
        assert session.send_tool_response.await_args.kwargs["function_responses"][0].response == {"status":"wait_for_user"}
        assert [e["type"] for e in sent] == [
            "session.started", "caption.delta", "audio.start", "audio.end", "session.ended"]
        assert sent[1]["payload"] == {"text":"Mock caption", "speaker":"assistant"}
        assert sent[3]["payload"]["interrupted"]
        ws.send_bytes.assert_awaited_once_with(b"\x03pcm")

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))
