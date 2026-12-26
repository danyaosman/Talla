"""Day 1 feasibility probes. Offline unless an explicit synthetic probe is requested."""
import asyncio
import io
from typing import Literal

from google.adk.tools import FunctionTool
from google.genai import types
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
    raise SystemExit("External probes disabled here. Use the bounded experiment entry points.")


if __name__ == "__main__":
    asyncio.run(probe("offline"))
