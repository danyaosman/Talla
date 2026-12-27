"""Synthetic-only Gemini Live bridge for one founder-approved experiment."""
import asyncio
import base64
import io
import json
import wave
import os
from datetime import datetime, UTC
from time import monotonic

from fastapi import WebSocket
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from .studio import RecommendRequest
from google.genai import types
from PIL import Image, ImageDraw

from . import lab
from .probes import live_config, check_connection


def fixtures():
    speech = []
    for i in ([5] if os.getenv("CATALOG_LIVE") == "style" else range(5)):
        with wave.open(str(lab.OUT / f"voice{i}.wav")) as wav:
            if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (16000, 2, 1):
                raise ValueError("Unexpected audio format")
            raw = wav.readframes(wav.getnframes())
            speech.append(raw + bytes(-len(raw) % 640))
    im = Image.new("RGB", (320, 180), "white")
    ImageDraw.Draw(im).ellipse((92, 22, 228, 158), fill="red")
    frame = io.BytesIO()
    im.save(frame, format="JPEG")
    return speech, frame.getvalue()


def style_tool() -> types.Tool:
    return types.Tool(function_declarations=[types.FunctionDeclaration(
        name="submit_request",
        description="Select a research outfit for the spoken request. Convert dirhams into integer fils.",
        parameters=types.Schema(type="OBJECT", properties={
            "section": types.Schema(type="STRING", enum=["men", "women"]),
            "budget_fils": types.Schema(type="INTEGER"),
            "inclusive": types.Schema(type="BOOLEAN", description="False for under"),
            "shoes": types.Schema(type="BOOLEAN"),
            "occasion": types.Schema(type="STRING", enum=["office", "dinner", "summer"]),
        }, required=["section","budget_fils","inclusive","shoes","occasion"]))])


class SpokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    section: Literal["men", "women"]
    budget_fils: int = Field(gt=0, le=2000000)
    inclusive: bool
    shoes: bool
    occasion: Literal["office", "dinner", "summer"]

    def request(self) -> RecommendRequest:
        return RecommendRequest(prompt=self.occasion, gender=self.section,
                                maxSpendMinor=self.budget_fils, inclusive=self.inclusive,
                                shoes=self.shoes)


def check_fixture(args: dict) -> RecommendRequest:
    # Check the transcript-independent ground truth for voice5.wav before spending.
    patch = SpokenRequest.model_validate(args)
    if patch != SpokenRequest(section="men", budget_fils=50000, inclusive=False,
                              shoes=True, occasion="dinner"):
        raise ValueError("Spoken constraints differ from the approved fixture")
    return patch.request()


async def deliver_selection(session, call, api, state, emit, active) -> None:
    from .catalog_director import Gemini
    if not active() or call.id in state.turns.seen:
        return
    try:
        request = check_fixture(call.args)
        lab.reserve("style-adk")
        model = Gemini(model=lab.MODELS["REASONING_MODEL"], client=api, use_interactions_api=False)
    except (ValueError, RuntimeError, OSError):
        await emit("turn.failed", turn_id=call.id, status="failed", code="REQUEST_REJECTED")
        result = {"status":"rejected", "outfits":[]}
    else:
        result = await state.turns.submit_request(
            call.id, request, state.profile(), emit, active, model=model)
    if not active() or result is None:
        return
    response = {"status":result["status"], "reason":result.get("reason"),
                "stock":"unverified", "looks":[
                    {"total_aed": look["total_aed"], "reason":look["reason"],
                     "products":[i["name"] for i in look["items"]]}
                    for look in result["outfits"]]}
    await session.send_tool_response(function_responses=[
        types.FunctionResponse(id=call.id, name=call.name, response=response)])


async def bridge(ws: WebSocket, sid: str, generation: str, active):
    start = monotonic()
    seq = count = frames = output = tools = 0
    phase = os.getenv("CATALOG_LIVE")
    stage = "configuration"
    interrupted = terminated = False
    handle = None
    words = {"user":"", "assistant":""}
    speech, jpeg = fixtures()
    silence = bytes(640)
    allowed = {s[i:i+640] for s in speech for i in range(0, len(s), 640)}
    allowed.add(silence)
    last_frame = last_voice = 0.0
    pending = False
    mic = camera = False
    lock = asyncio.Lock()

    selection = None
    submitted = set()

    def interrupt_selection():
        if selection and not selection.done():
            selection.cancel()

    async def emit(event, *, run_id=None, turn_id=None, **data):
        nonlocal seq
        async with lock:
            seq += 1
            await ws.send_json(dict(v=1, type=event, seq=seq, generationId=generation,
                                    sessionId=sid, runId=run_id, turnId=turn_id,
                                    at=datetime.now(UTC).isoformat(),
                                    payload=data))

    async def submit(session, call):
        try:
            await deliver_selection(session, call, api, ws.state, emit, active)
        except Exception:
            if active():
                await emit("turn.failed", turn_id=call.id, status="failed", code="DELIVERY_FAILED")

    async def upstream(session):
        nonlocal mic, camera, count, frames, last_voice, pending, last_frame, terminated
        while active():
            try:
                msg = await asyncio.wait_for(ws.receive(), 1)
            except TimeoutError:
                continue
            if not active() or msg["type"] == "websocket.disconnect":
                return
            if msg.get("bytes") is None:
                event = json.loads(msg["text"])
                match event["type"]:
                    case "media.set":
                        mic = event["payload"]["mic"] is True
                        camera = event["payload"]["camera"] is True
                    case "session.end":
                        await emit("session.ended", status="ended")
                        terminated = True
                        return
                    case "turn.interrupt":
                        interrupt_selection()
                        await emit("audio.end", interrupted=True)
                    case "ping":
                        await emit("pong", audioPackets=count, cameraFrames=frames)
                    case _:
                        raise ValueError("Unexpected event")
                continue
            data = msg["bytes"]
            t = monotonic()
            if mic and data[:1] == b"\x01" and data[1:] in allowed:
                if count >= min(13500, 100 + (t-start)*51):
                    raise ValueError("Audio limit")
                count += 1
                if data[1:] != silence:
                    last_voice = t
                    pending = True
                await session.send_realtime_input(audio=types.Blob(
                    data=data[1:], mime_type="audio/pcm;rate=16000"))
            elif camera and data == b"\x02" + jpeg:
                if t-last_frame >= .95 and frames < 270:
                    frames += 1
                    last_frame = t
                    await session.send_realtime_input(video=types.Blob(data=jpeg, mime_type="image/jpeg"))
            else:
                raise ValueError("Unapproved media")

    async def downstream(session):
        nonlocal handle, output, tools, pending, interrupted, selection
        playing = False
        while active():
            async for event in session.receive():
                if not active():
                    return
                if event.session_resumption_update:
                    update = event.session_resumption_update
                    handle = update.new_handle if update.resumable else None
                if event.usage_metadata:
                    lab.record("usage", start, usage=event.usage_metadata.model_dump(mode="json"))
                cancellation = getattr(event, "tool_call_cancellation", None)
                if cancellation and submitted.intersection(cancellation.ids or []):
                    interrupt_selection()
                if event.tool_call:
                    for call in event.tool_call.function_calls or []:
                        if phase == "style" and call.name == "submit_request":
                            if not call.id:
                                raise ValueError("Missing tool ID")
                            if call.id in submitted:
                                continue
                            if tools:
                                raise ValueError("Synthetic selection limit")
                            tools += 1
                            submitted.add(call.id)
                            selection = asyncio.create_task(submit(session, call))
                            continue
                        if phase == "style" or tools or call.name != "check_connection" or call.args:
                            raise ValueError("Tool rejected")
                        tools += 1
                        await session.send_tool_response(function_responses=[
                            types.FunctionResponse(id=call.id, name=call.name, response=check_connection())])
                        lab.record("tool_result_sent", start)
                content = event.server_content
                if not content:
                    continue
                if content.interrupted:
                    interrupt_selection()
                    interrupted = True
                    lab.record("interrupted", start)
                    await emit("audio.end", interrupted=True)
                    playing = False
                for speaker, transcript in (("user", content.input_transcription),
                                            ("assistant", content.output_transcription)):
                    if transcript and transcript.text:
                        words[speaker] += transcript.text.lower()
                        await emit("caption.delta", text=transcript.text, speaker=speaker)
                        lab.record("caption", start, speaker=speaker, chars=len(transcript.text))
                if event.data and not content.interrupted:
                    if not playing:
                        playing = True
                        await emit("audio.start", speaker="assistant")
                        if pending:
                            lab.record("first_audio", start, since_input_ms=round((monotonic()-last_voice)*1000))
                            pending = False
                    output += len(event.data)
                    if output > 48000*90:
                        raise ValueError("Output limit")
                    await ws.send_bytes(b"\x03"+event.data)
                if content.turn_complete:
                    playing = False
                    await emit("audio.end", interrupted=False)

    try:
        api = lab.client()
        if phase == "long" and not (lab.OUT / "catalog" / "smoke-passed").exists():
            raise ValueError("Smoke gate closed")
        async with asyncio.timeout(50 if phase in ("smoke","style") else 270), api.aio as client:
            first = 1 if phase or os.getenv("LAB_RECONNECT") == "1" else 0
            for attempt in range(first, 2):
                cfg = live_config()
                cfg.http_options = types.HttpOptions(
                    base_url="https://generativelanguage.googleapis.com",
                    api_version="v1beta",
                )
                cfg.session_resumption = types.SessionResumptionConfig(handle=handle)
                cfg.system_instruction = "Use check_connection only on request. Answer briefly in English."
                reservation = "catalog-" + phase if phase else ("resume" if attempt else "live")
                if phase == "style":
                    reservation = "style-live"
                    cfg.tools = [style_tool()]
                    cfg.system_instruction = ("Call submit_request once for the spoken request. "
                                              "Use only returned products and totals. State stock is unverified. On failure or no match ask for clarification and never invent items.")
                if phase == "smoke" and os.getenv("LAB_TOPUP_SMOKE") in ("1","2"):
                    reservation = "catalog-smoke-topup"
                slot = int(os.environ["LAB_TOPUP_SMOKE"]) - 1 if reservation == "catalog-smoke-topup" else 0
                lab.reserve(reservation, slot)
                stage = "provider connection or setup"
                async with client.live.connect(model=lab.MODELS["LIVE_MODEL"], config=cfg) as session:
                    stage = "media streaming"
                    lab.record("connected", start, resumed=bool(handle))
                    if attempt == first:
                        await emit("session.started", status="real",
                                   speech=[base64.b64encode(x).decode() for x in speech],
                                   jpeg=base64.b64encode(jpeg).decode())
                    tasks = [asyncio.create_task(fn(session)) for fn in (upstream, downstream)]
                    try:
                        done, _ = await asyncio.wait(tasks, timeout=None if attempt else 130,
                                                     return_when=asyncio.FIRST_COMPLETED)
                        if done:
                            for task in done:
                                task.result()
                            return
                        if not handle:
                            raise RuntimeError("No resume handle")
                    finally:
                        if selection:
                            tasks.append(selection)
                        for task in tasks:
                            task.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
    except Exception as exc:
        received = getattr(exc, "rcvd", None)
        status = getattr(getattr(exc, "response", None), "status_code", None)
        lab.record("live_failed", start, phase=phase, stage="HTTP upgrade" if status else stage,
                   close_code=getattr(received, "code", None), **lab.diagnostic(exc))
        await ws.close(1011)
    finally:
        if (phase == "smoke" and terminated and interrupted and tools and count and frames
                and output and words["user"] and all(word in words["assistant"] for word in ("red","circle"))):
            (lab.OUT / "catalog").mkdir(exist_ok=True)
            (lab.OUT / "catalog" / "smoke-passed").touch()
        lab.record("ended", start, packets=count, frames=frames, output_bytes=output, tools=tools,
                   input_caption=bool(words["user"]), output_caption=bool(words["assistant"]),
                   shape_match=all(w in words["assistant"] for w in ("red", "circle")),
                   keyword_heard="tulip" in words["assistant"])
