"""One styling coordinator per authenticated session. No media or credentials."""
import asyncio
import json

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException

from .studio import Profile, RecommendRequest, style


class LocalDirector(BaseLlm):
    """Run the real ADK runner offline with a deterministic, labeled response."""
    model: str = "mock-director"

    async def generate_content_async(self, llm_request, stream: bool = False):
        payload = json.loads(llm_request.contents[-1].parts[0].text)
        bundle = payload["shortlisted_bundles"][0]
        colors = [p["primary_color"] for p in payload["products"] if p["id"] in bundle["ids"]]
        answer = dict(ids=bundle["ids"], reason=", ".join(colors) + ". Ranked locally by preferences and cost.")
        yield LlmResponse(content=types.Content(role="model", parts=[
            types.Part.from_text(text=json.dumps(answer))]))


@dataclass
class Turns:
    on_commit: Callable | None = None
    version: int = 0
    current: dict | None = None
    last: dict | None = None
    seen: set[str] = field(default_factory=set)
    running: str | None = None

    async def submit_request(
        self, turn_id: str, request: RecommendRequest, profile: Profile,
        emit: Callable[..., Awaitable[None]], active: Callable[[], bool],
        model=None, run_id: str | None = None,
    ) -> dict | None:
        if not active() or turn_id in self.seen:
            return None
        if self.running or len(self.seen) >= 64:
            raise HTTPException(409, "Turn unavailable")
        self.seen.add(turn_id)
        run = run_id or uuid4().hex
        self.running = run
        base = self.version
        start = monotonic()

        async def event(kind: str, **payload) -> None:
            if active() and self.running == run:
                await emit(kind, run_id=run, turn_id=turn_id, **payload)

        try:
            async with asyncio.timeout(12):
                await event("agent.started", name="style_director", attempt=1)
                try:
                    if "dinner" in request.prompt.casefold() and request.shoes is False:
                        raise HTTPException(422, "Dinner looks include shoes. Choose a different occasion?")
                    result = await style(request, profile, model or LocalDirector(), notify=event)
                except HTTPException as exc:
                    if exc.status_code != 422:
                        raise
                    result = dict(status="clarification", reason=exc.detail, outfits=[])
                if model is None:
                    result["mode"] = "mock"
                if not active() or self.version != base or self.running != run:
                    return None
                elapsed = round((monotonic()-start)*1000)
                if elapsed >= 12000:
                    raise TimeoutError
                if result["outfits"]:
                    if self.on_commit:
                        self.on_commit()
                    self.version += 1
                    result.update(outfitId=uuid4().hex, version=self.version)
                    self.current = result
                self.last = dict(turnId=turn_id, runId=run, result=result)
                await event("agent.completed", name="style_director", attempt=1, durationMs=elapsed)
                if result["outfits"]:
                    await event("outfit.ready", **result)
                await event("turn.completed", status=result["status"], clarification=result.get("reason"))
                return result
        except (TimeoutError, HTTPException, ValueError) as exc:
            code = "TIMEOUT" if isinstance(exc, TimeoutError) else "DIRECTOR_FAILED"
            if active():
                self.last = dict(turnId=turn_id, runId=run, code=code)
                await event("agent.failed", name="style_director", attempt=1, code=code)
                await event("turn.failed", status="failed", code=code)
            return {"status":"failed", "outfits":[], "code":code}
        finally:
            if self.running == run:
                self.running = None
