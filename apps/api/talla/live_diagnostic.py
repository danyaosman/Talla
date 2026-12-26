"""One opt-in SDK handshake. Default execution never opens a socket."""
import argparse
import asyncio
import json
from time import monotonic
from unittest.mock import patch
from urllib.request import getproxies

from google import genai
from google.genai import types
from websockets.client import ClientProtocol
from websockets.uri import parse_uri

from . import lab
from .probes import live_config

HOST = "generativelanguage.googleapis.com"
PATH = "/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"


def minimal() -> types.LiveConnectConfig:
    return types.LiveConnectConfig(response_modalities=["AUDIO"])


def candidate_config() -> types.LiveConnectConfig:
    config = minimal()
    config.http_options = types.HttpOptions(base_url="https://" + HOST, api_version="v1beta")
    return config


async def inspect_path(normalized: bool, full_setup: bool, beta: bool = False) -> dict:
    """Intercept before transport and construct the websockets HTTP request locally."""
    result = {}

    class Captured(Exception):
        pass

    def capture(uri, **options):
        target = parse_uri(uri)
        path = ClientProtocol(target).connect().path
        if target.host != HOST or target.query or path.lstrip("/") not in (PATH[1:], PATH[1:].replace("v1beta", "v1")):
            raise ValueError("Unexpected endpoint. Withholding connection details.")
        result.update(host=target.host, path=path, secure=target.secure,
                      api_key_auth=any(k.lower() == "x-goog-api-key"
                                       for k in options["additional_headers"]))
        raise Captured

    with patch.object(lab, "key", return_value="offline"), patch("google.genai.live.ws_connect", capture):
        client = lab.client()
        result.update(version=genai.__version__, vertex=client.vertexai,
                      proxy_configured=bool(set(getproxies()) & {"wss","https","http","socks"}))
        config = live_config() if full_setup else minimal()
        if normalized or beta:
            config.http_options = types.HttpOptions(
                base_url="https://" + HOST if normalized else None,
                api_version="v1beta" if beta else None)
        if full_setup:
            config.session_resumption = types.SessionResumptionConfig()
            config.system_instruction = "Use check_connection only on request. Answer briefly in English."
        async with client.aio as api:
            try:
                async with api.live.connect(model=lab.MODELS["LIVE_MODEL"], config=config):
                    raise AssertionError("Intercept failed")
            except Captured:
                return result
    raise AssertionError("No request constructed")


async def main(connect: bool = False) -> None:
    for normalized, full, beta in [(False, True, False), (False, True, True), (True, True, True), (True, False, True)]:
        result = await inspect_path(normalized, full, beta)
        print(json.dumps(dict(result, normalized=normalized, full_setup=full, beta=beta)))
        if normalized and (result["path"] != PATH or not result["api_key_auth"]
                           or result["vertex"] or not result["secure"]):
            raise SystemExit("Unsafe or unexpected diagnostic route")
    if not connect:
        return

    start = monotonic()
    lab.reserve("live-path-probe")
    try:
        async with asyncio.timeout(20), lab.client().aio as api:
            async with api.live.connect(model=lab.MODELS["LIVE_MODEL"], config=candidate_config()):
                lab.record("minimal_setup_complete", start)
                print("Setup accepted. No media or text sent.")
    except Exception as exc:
        details = lab.diagnostic(exc)
        details["close_code"] = getattr(getattr(exc, "rcvd", None), "code", None)
        lab.record("minimal_setup_failed", start, **details)
        raise SystemExit(json.dumps(details)) from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--connect", action="store_true", help="Requires separate founder authorization")
    asyncio.run(main(parser.parse_args().connect))
