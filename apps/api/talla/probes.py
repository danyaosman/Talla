"""Day 1 feasibility probes. Offline unless an explicit synthetic probe is requested."""
import argparse
import asyncio
import io
import os
from typing import Literal

from google import genai
from google.adk.tools import FunctionTool
from google.genai import types
from openai import AsyncOpenAI
from PIL import Image
from pydantic import BaseModel, ConfigDict


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_id: str


def check_connection() -> dict[str, str]:
    """Check the synthetic studio connection without accessing user data."""
    return {"status": "connected"}


def live_config() -> types.LiveConnectConfig:
    tool = FunctionTool(func=check_connection)
    return types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        context_window_compression=types.ContextWindowCompressionConfig(
            sliding_window=types.SlidingWindow()
        ),
        tools=[types.Tool(function_declarations=[
            types.FunctionDeclaration(name=tool.name, description=tool.description)
        ])],
    )


def synthetic_inputs() -> list[types.Part]:
    parts = [types.Part.from_text(text="Arrange the two color swatches side by side.")]
    for color in ("ivory", "maroon"):
        buffer = io.BytesIO()
        Image.new("RGB", (128, 128), color).save(buffer, format="PNG")
        parts.append(types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/png"))
    return parts


async def select(provider: Literal["openai", "gemini"], client, model: str) -> Selection:
    if not model.strip():
        raise ValueError("Explicit reasoning model required")
    prompt = "Synthetic test. Choose the first ID from [item-a, item-b]."
    if provider == "openai":
        result = await client.responses.parse(model=model, input=prompt, text_format=Selection)
        choice = Selection.model_validate(result.output_parsed)
    elif provider == "gemini":
        result = await client.models.generate_content(
            model=model, contents=prompt, config=types.GenerateContentConfig(
                response_mime_type="application/json", response_schema=Selection
            )
        )
        choice = Selection.model_validate_json(result.text)
    else:
        raise ValueError("Unknown reasoning provider")
    if choice.selected_id not in ("item-a", "item-b"):
        raise ValueError("Unknown synthetic ID")
    return choice


async def probe(kind: str) -> None:
    config = live_config()
    if kind == "offline":
        assert config.tools and len(synthetic_inputs()) == 3
        print("Offline SDK configuration only. No model calls.")
        return
    if os.getenv("ALLOW_SYNTHETIC_PROBES") != "yes":
        raise SystemExit("External probes disabled")
    if kind == "openai":
        async with AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"], max_retries=0) as api:
            print(await select(kind, api, os.environ["REASONING_MODEL"]))
        return
    opts = types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1))
    async with genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=opts).aio as api:
        if kind == "gemini":
            print(await select(kind, api, os.environ["REASONING_MODEL"]))
        elif kind == "image":
            result = await api.models.generate_content(
                model=os.environ["IMAGE_MODEL"], contents=synthetic_inputs(),
                config=types.GenerateContentConfig(response_modalities=["IMAGE"])
            )
            if not any(p.inline_data and p.inline_data.data for p in result.parts or []):
                raise RuntimeError("No image returned")
            print("Synthetic image returned. Fidelity untested.")
        elif kind == "live":
            async with api.live.connect(model=os.environ["LIVE_MODEL"], config=config) as session:
                await session.send_client_content(
                    turns=types.Content(role="user", parts=[
                        types.Part.from_text(text="Call check_connection now, then say ready.")
                    ]), turn_complete=True
                )
                called = False
                while True:
                    async for event in session.receive():
                        if event.tool_call:
                            for call in event.tool_call.function_calls or []:
                                if called or call.name != "check_connection" or call.args:
                                    raise ValueError("Unexpected tool request")
                                await session.send_tool_response(function_responses=[
                                    types.FunctionResponse(id=call.id, name=call.name,
                                                           response=check_connection())
                                ])
                                called = True
                        if called and event.data:
                            print("Live tool and audio received")
                            return
                    if not called:
                        raise RuntimeError("Tool was not invoked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", nargs="?", default="offline",
                        choices=["offline", "live", "image", "gemini", "openai"])
    asyncio.run(asyncio.wait_for(probe(parser.parse_args().kind), 60))
