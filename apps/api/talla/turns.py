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

from .studio import apply_temporary, interpret, Profile, RecommendRequest, style, select_look, snapshot, cat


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
        model=None, run_id: str | None = None, action="new", role="", preference="",
    ) -> dict | None:
        if not active() or turn_id in self.seen:
            return None
        if self.running:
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
            async with asyncio.timeout(40):
                await event("agent.started", name="style_director", attempt=1)
                try:
                    if action=="swap" and not self.current:
                        raise HTTPException(422,"Which garment would you like to replace?")
                    if action != "new" and self.current:
                        look = self.current["outfits"][0]
                        ids = [i["product_id"] for i in look["items"]]
                        q = cat.Request(prompt=request.prompt, **self.current["constraints"])
                        if action == "cheaper" and look["total_minor"] <= q.budget:
                            q.budget, q.inclusive = look["total_minor"], False
                        if action == "modest":
                            q.modest = True
                        if action == "elegant":
                            q.occasion = "evening"
                            q.styles = ["elegant", "formal"]
                        if preference:
                            apply_temporary(q,preference,descriptor=True)
                        swap, locked = None, []
                        if not role and action in ("another","swap") and len(request.requested)==1:
                            role=cat.slot(request.requested[0])
                        if action == "swap" or role:
                            role=cat.slot(role) if role else cat.group(snapshot()[ids[0]]) if len(ids)==1 else ""
                            old = next((i for i in ids if cat.group(snapshot()[i]) == role),None)
                            if not old:
                                raise HTTPException(422,"That piece is not in the current outfit.")
                            swap = (old,role)
                            locked = [i for i in ids if i!=old]
                        result = await select_look(q,model,notify=event,swap=swap,locked=locked,exclude=ids)
                    else:
                        if preference:
                            q=interpret(request,profile)
                            apply_temporary(q,preference,descriptor=True)
                            result=await select_look(q,model or LocalDirector(),notify=event)
                        else:
                            result = await style(request, profile, model or LocalDirector(), notify=event)
                except HTTPException as exc:
                    if exc.status_code not in (409,422):
                        raise
                    result = dict(status="clarification", reason=exc.detail, outfits=[])
                if model is None:
                    result["mode"] = "mock"
                if not active() or self.version != base or self.running != run:
                    return None
                elapsed = round((monotonic()-start)*1000)
                if elapsed >= 40000:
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
            code = "TIMEOUT" if isinstance(exc, TimeoutError) else ("GEMINI_QUOTA" if getattr(exc,"status_code",0)==429 else "DIRECTOR_FAILED")
            if active():
                self.last = dict(turnId=turn_id, runId=run, code=code)
                await event("agent.failed", name="style_director", attempt=1, code=code)
                await event("turn.failed", status="failed", code=code)
            return {"status":"failed", "outfits":[], "code":code}
        finally:
            if self.running == run:
                self.running = None
