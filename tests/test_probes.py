import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from talla.probes import Selection, live_config, probe, select, synthetic_inputs


def test_live_and_image_contracts():
    config = live_config()
    assert config.context_window_compression.sliding_window is not None
    assert config.input_audio_transcription is not None
    assert config.output_audio_transcription is not None
    assert config.tools[0].function_declarations[0].name == "check_connection"
    _, a, b = synthetic_inputs()
    assert a.inline_data.data != b.inline_data.data


@pytest.mark.parametrize("provider", ["gemini", "openai"])
@pytest.mark.parametrize("item", ["item-a", "invented"])
def test_selection(provider, item):
    choice = Selection(selected_id=item)
    call = AsyncMock(return_value=SimpleNamespace(
        text=choice.model_dump_json(), output_parsed=choice))
    api = SimpleNamespace(responses=SimpleNamespace(parse=call),
                          models=SimpleNamespace(generate_content=call))
    if item == "invented":
        with pytest.raises(ValueError, match="Unknown synthetic"):
            asyncio.run(select(provider, api, "fixture"))
    else:
        assert asyncio.run(select(provider, api, "fixture")) == choice
    assert call.await_count == 1


def test_no_paid_default(monkeypatch):
    monkeypatch.delenv("ALLOW_SYNTHETIC_PROBES", raising=False)
    with pytest.raises(SystemExit):
        asyncio.run(probe("image"))


def test_installed_sdk_surfaces():
    from google import genai
    from google.genai import types
    from openai import AsyncOpenAI

    async def inspect_clients():
        opts = types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1))
        async with genai.Client(api_key="synthetic", http_options=opts).aio as client:
            assert callable(client.live.connect)
            assert callable(client.models.generate_content)
            config = types.GenerateContentConfig(
                response_mime_type="application/json", response_schema=Selection)
            assert config.response_schema is Selection
        async with AsyncOpenAI(api_key="synthetic", max_retries=0) as client:
            assert callable(client.responses.parse)
    asyncio.run(inspect_clients())
