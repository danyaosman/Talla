"""One styling coordinator per authenticated session. No media or credentials."""
import asyncio
import json
import re

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException

from .studio import EXACT_FIELDS, apply_temporary, interpret, Profile, RecommendRequest, style, select_look, snapshot, cat


class LocalDirector(BaseLlm):
    """Run the real ADK runner offline with a deterministic, labeled response."""
    model: str = "mock-director"

    async def generate_content_async(self, llm_request, stream: bool = False):
        payload = json.loads(llm_request.contents[-1].parts[0].text)
        bundle = payload["shortlisted_bundles"][0]
        colors = [p["primary_color"] for group in payload["by_role"].values() for p in group if p["id"] in bundle["ids"]]
        answer = dict(ids=bundle["ids"], reason=", ".join(colors) + ". Ranked locally by preferences and cost.")
        answer["alternatives"] = [dict(ids=b["ids"],reason="Local alternative")
                                  for b in payload["shortlisted_bundles"][1:payload["count"]]]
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
    presented: set[tuple[str, ...]] = field(default_factory=set)
    pending: cat.Request | None = None

    def remember(self, result: dict, fresh: bool = False) -> None:
        if fresh:
            self.presented.clear()
        self.pending = None
        self.current = result
        for look in result["outfits"]:
            self.presented.add(tuple(sorted(i["product_id"] for i in look["items"])))

    def select_rank(self, rank: int) -> dict:
        current = self.current
        if self.running or not current or not any(o["rank"]==rank for o in current["outfits"]):
            raise HTTPException(409,"Choose one of the available looks.")
        if current.get("rank",1) != rank:
            self.version += 1
            if self.on_commit:
                self.on_commit(rank)
            self.current = dict(current,version=self.version,rank=rank,intent="select")
        return self.current

    async def submit_request(
        self, turn_id: str, request: RecommendRequest, profile: Profile,
        emit: Callable[..., Awaitable[None]], active: Callable[[], bool],
        model=None, run_id: str | None = None, action="auto", role="", preference="", reject_role="",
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
                    text = request.prompt.casefold()
                    if action == "auto":
                        action = ("swap" if re.search(r"\b(replace|swap|keep everything else)\b", text)
                                  else "another" if re.search(r"\b(another|different|next look)\b", text)
                                  else "refine" if re.match(r"(make it|actually|instead|change |also |keep )", text)
                                  else "new")
                    if role and action=="new" and self.current and not request.release:
                        action = "swap"
                    swap, locked = None, []
                    fresh = interpret(request, profile)
                    q = fresh
                    if action == "swap" and not self.current:
                        raise HTTPException(422, "Which garment would you like to replace?")
                    if action != "new" and (self.current or self.pending):
                        previous = self.current
                        look = next(o for o in previous["outfits"] if o["rank"] == previous.get("rank",1)) if previous else None
                        ids = [i["product_id"] for i in look["items"]] if look else []
                        if self.pending and action != "swap":
                            q = self.pending.model_copy(deep=True)
                        else:
                            q = cat.Request(prompt=request.prompt, **previous["constraints"])
                        if action != "swap":
                            if request.clear_budget or "no specific budget" in text:
                                q.budget, q.inclusive = None, True
                            elif fresh.budget is not None:
                                if fresh.budget != q.budget or request.inclusive is not None or request.maxSpendMinor is None:
                                    q.budget, q.inclusive = fresh.budget, fresh.inclusive
                            if request.gender:
                                q.gender = request.gender
                            if request.shoes is not None:
                                q.shoes = request.shoes
                            if fresh.occasion:
                                q.occasion = fresh.occasion
                            if request.modest is not None or fresh.modest:
                                q.modest = fresh.modest
                            if request.full_look:
                                q.requested = []
                            elif action == "refine" and request.requested:
                                q.requested = fresh.requested
                            if request.structure != "any":
                                q.structure = request.structure
                        q.owned = list(dict.fromkeys(q.owned + fresh.owned))
                        if fresh.owned_style:
                            q.owned_style = ", ".join(dict.fromkeys(filter(None,[q.owned_style,fresh.owned_style])))[:100]
                        if "shoes" in q.owned:
                            q.shoes = False
                        if request.release:
                            target = cat.slot(role) if role else next(iter(cat.exact_roles(q))) if len(cat.exact_roles(q))==1 else ""
                            if not target:
                                raise HTTPException(422,"Which piece may I change?")
                            for key in request.release:
                                getattr(q,EXACT_FIELDS[key]).pop(target,None)
                        for field_name in EXACT_FIELDS.values():
                            changes = getattr(fresh,field_name)
                            existing = getattr(q,field_name)
                            if action=="swap" and any(k in existing and cat.normalized(existing[k])!=cat.normalized(v)
                                                      for k,v in changes.items()):
                                raise HTTPException(422,"May I change the existing garment requirement?")
                            existing.update(changes)
                        if action == "cheaper" and look:
                            q.budget, q.inclusive = look["total_minor"], False
                        if action == "modest":
                            q.modest = True
                        if action == "elegant":
                            q.occasion, q.styles = "evening", ["elegant", "formal"]
                        if reject_role:
                            rejected = [i for i in ids if cat.group(snapshot()[i]) == cat.slot(reject_role)]
                            if not rejected:
                                raise HTTPException(422, "Which piece should I avoid?")
                            q.excluded = sorted(set(q.excluded + rejected))
                        if action == "swap":
                            if not role and len(fresh.requested) == 1:
                                role = cat.slot(fresh.requested[0])
                            role = cat.slot(role) if role else cat.group(snapshot()[ids[0]]) if len(ids)==1 else ""
                            old = next((i for i in ids if cat.group(snapshot()[i]) == role),None)
                            if not old:
                                raise HTTPException(422,"Which piece should I replace?")
                            swap = (old,role)
                            locked = [i for i in ids if i != old]
                    if action != "new" and self.current and action == "refine":
                        for key in ("styles","patterns","fits","preferred_materials","colors","retailers"):
                            if getattr(fresh,key) != getattr(profile,key):
                                setattr(q,key,getattr(fresh,key))
                    if preference:
                        apply_temporary(q,preference,descriptor=True)
                    result = await select_look(q,model or LocalDirector(),notify=event,swap=swap,locked=locked,
                                               history=self.presented if action!="new" else set(),
                                               count=request.alternatives)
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
                        self.on_commit(1)
                    self.version += 1
                    result.update(outfitId=uuid4().hex, version=self.version)
                    result.update(intent=action, rank=1, locked=list(locked))
                    self.remember(result, fresh=action=="new")
                else:
                    result["previous_preserved"] = self.current is not None
                    if self.current and result.get("reason") and "unchanged" not in result["reason"]:
                        result["reason"] += " Your previous look is still selected."
                    if result["status"] == "unsatisfiable":
                        self.pending = q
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
