"""Day 3A read-only demo catalog, user profile, and deterministic outfit recommendation API."""
import asyncio
import re
from decimal import Decimal
from functools import lru_cache
from typing import Literal

from . import catalog_director as director

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import lab
from . import catalog_lab as cat


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    gender: Literal["women", "men"] = "women"
    budget_aed: int = Field(default=1000, ge=50, le=20000)
    modest: bool = False
    colors: list[str] = Field(default_factory=list, max_length=10)
    styles: list[str] = Field(default_factory=list, max_length=6)
    fits: list[str] = Field(default_factory=list, max_length=6)
    preferred_materials: list[str] = Field(default_factory=list, max_length=6)
    sizes: dict[str, str] = Field(default_factory=dict)


class RecommendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: str = Field(min_length=3, max_length=300)
    gender: Literal["women", "men"] | None = None
    budget_aed: int | None = Field(default=None, ge=1, le=20000)
    maxSpendMinor: int | None = Field(default=None, ge=1, le=2000000)
    inclusive: bool | None = None
    modest: bool | None = None
    shoes: bool | None = None
    structure: Literal["any", "separates", "dress", "abaya"] = "any"
    occasion: str = Field(default="", max_length=40)


def snapshot() -> dict:
    try:
        folder = lab.ROOT / "data" / "catalog"
        names = ("catalog", "catalog_sources", "outfit_examples")
        return _snapshot(tuple((folder / f"talla_{name}.json").stat().st_mtime_ns for name in names))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(503, "Research catalog unavailable or invalid") from error


@lru_cache(maxsize=1)
def _snapshot(revision: tuple[int, ...]) -> dict:
    return cat.read(lab.ROOT / "data" / "catalog")[0]


def interpret(body: RecommendRequest, profile: Profile) -> cat.Request:
    text = body.prompt.casefold()
    amounts = list(re.finditer(r"\b(under|below|less than|at most|up to|max(?:imum)?)\s*(?:aed\s*)?(\d+(?:\.\d{1,2})?)\b", text))
    if len(amounts) > 1 or (not amounts and re.search(r"\b(?:under|below|less than|at most|up to|aed)\b", text)):
        raise HTTPException(422, "Specify one numeric limit such as under AED 500")
    amount = amounts[0] if amounts else None
    if body.maxSpendMinor and body.budget_aed:
        raise HTTPException(422, "Use one budget")
    budget = body.maxSpendMinor or (body.budget_aed or profile.budget_aed) * 100
    inclusive = body.inclusive
    if amount:
        spoken = int(Decimal(amount[2]) * 100)
        if not 0 < spoken <= 2000000 or re.match(r"[.,]\d", text[amount.end():]) or ((body.budget_aed or body.maxSpendMinor) and budget != spoken):
            raise HTTPException(422, "Use one positive budget")
        budget = spoken
        inclusive = amount[1] not in {"under", "below", "less than"}
    def mentions(pattern: str) -> bool:
        return bool(re.search(r"\b(?:" + pattern + r")\b", text))

    if (mentions("men|man") and mentions("women|woman")) or (
        body.gender == "men" and mentions("women|woman")) or (
        body.gender == "women" and mentions("men|man")):
        raise HTTPException(422, "Which collection should I use?")
    if mentions("dinner") and mentions("without shoes|no shoes"):
        raise HTTPException(422, "Dinner looks include shoes. Would you like a different occasion?")
    if mentions("owned|own|already have|my own") and not mentions("handbag|bag"):
        raise HTTPException(422, "Owned items require confirmation. Please request a catalog look.")
    own_bag = mentions("handbag|bag") and mentions("owned|own|already have|my own")
    occasion = body.occasion or next((tag for pattern,tag in [
        ("office|work|business", "office"), ("dinner|evening","evening"),
        ("summer|heat|hot","summer"), ("smart casual","smart casual"),
        ("family|modest","modest"), ("casual","casual")] if mentions(pattern)), "")
    structure = body.structure
    if structure == "any":
        structure = next((k for k in ("abaya","dress","separates") if mentions(k)), "any")
    section = "women" if mentions("women|woman") else "men" if mentions("men|man") else profile.gender
    shoes = body.shoes
    if shoes is None:
        shoes = mentions("dinner|shoes|sneakers") and not mentions("without shoes|no shoes")
    return cat.Request(
        prompt=body.prompt, gender=body.gender or section, budget=budget,
        inclusive=True if inclusive is None else inclusive, shoes=shoes,
        modest=body.modest if body.modest is not None else profile.modest or mentions("modest"),
        required_categories=[k for k in ("shirt","trousers","skirt","jeans") if mentions(k)],
        accessories=(["handbag"] if mentions("handbag|bag") and not own_bag else [])
                    + (["belt"] if mentions("belt") else []),
        structure=structure, occasion=occasion, prefer_layer=mentions("layer|blazer|abaya"),
        sizes=profile.sizes, colors=profile.colors, fits=profile.fits, styles=profile.styles,
        preferred_materials=profile.preferred_materials + (["linen","cotton"] if occasion=="summer" else []))


def _public_item(item: dict) -> dict:
    return {
        "product_id": item["product_id"],
        "image_urls": item["images"]["display_urls"],
        "image_count": item["images"]["image_count"],
        "name": item["name"],
        "retailer": item["retailer"],
        "gender": item["gender"],
        "category": item["category"],
        "price_minor": item["pricing"]["current_price_minor"],
        "price_aed": item["pricing"]["current_price_minor"] / 100,
        "currency": "AED",
        "primary_color": item["attributes"]["primary_color"],
        "material": item["attributes"]["material"],
        "fit": item["attributes"]["fit"],
        "sleeve_length": item["attributes"]["sleeve_length"],
        "garment_length": item["attributes"]["garment_length"],
        "sizes": cat.labels(item),
        "availability": "unverified",
        "authorizationStatus": "research_only",
        "url": item["commerce"]["product_url"],
        "verified": item["commerce"]["last_verified_at"],
        "brand": item["brand"],
        "vto": "personal" if lab.personal() else "blocked",
    }


def studio_routes(principal, model=None, profiles=None, sessions=None) -> APIRouter:
    router = APIRouter(prefix="/v1")
    profiles = {} if profiles is None else profiles

    @router.get("/catalog")
    def get_catalog(uid: str = Depends(principal)) -> dict:
        del uid
        return {
            "subset": "uae_research_snapshot",
            "mode": "research",
            "authorized_count": 0,
            "items": [_public_item(item) for item in snapshot().values()],
        }

    @router.get("/profile")
    def get_profile(uid: str = Depends(principal)) -> dict:
        profile = profiles.get(uid, Profile())
        return {"uid": uid, "profile": profile.model_dump()}

    @router.put("/profile")
    def put_profile(body: Profile, uid: str = Depends(principal)) -> dict:
        profiles[uid] = body
        return {"uid": uid, "profile": body.model_dump()}

    @router.post("/outfits/recommend")
    async def recommend(body: RecommendRequest, uid: str = Depends(principal)) -> dict:
        result = await style(body, profiles.get(uid, Profile()), model)
        if sessions is not None and result["outfits"]:
            from .live import identifier, now, new_session
            sid = next((k for k,s in sessions.items() if s.uid==uid and s.expires>now()),None)
            if not sid:
                sid = identifier()
                sessions[sid] = new_session(sessions,sid,uid)
            session = sessions[sid]
            session.preview.invalidate()
            session.turns.version += 1
            result.update(sessionId=sid,outfitId=identifier(),version=session.turns.version)
            session.turns.current = result
        return result

    return router


async def style(body: RecommendRequest, profile: Profile, model=None, *, notify=None) -> dict:
    return await select_look(interpret(body,profile),model,notify=notify)


async def select_look(q: cat.Request, model=None, *, notify=None, locked=(), swap=None, exclude=()) -> dict:
    if notify:
        await notify("tool.started", name="search_catalog", attempt=1)
    pool = cat.search(snapshot(), q)
    valid = cat.bundles(pool, q)
    if swap:
        old,role = swap
        valid = [b for b in valid if set(locked) <= set(b["ids"]) and old not in b["ids"]
                 and len(b["ids"])==len(locked)+1
                 and any(cat.group(pool[i])==role for i in b["ids"] if i not in locked)]
        if not valid:
            raise HTTPException(409,"No replacement keeps the other pieces and your constraints.")
    if exclude:
        valid = [b for b in valid if set(b["ids"]) != set(exclude)]
        if not valid:
            raise HTTPException(422,"No different outfit matches those constraints.")
    shortlist = valid[:3]
    if notify:
        await notify("tool.completed", name="search_catalog", attempt=1, count=len(shortlist))
    mode = "adk" if model else "mock"
    response = dict(mode=mode, feasible_count=len(valid), shortlist_count=len(shortlist),
                    vto="personal" if lab.personal() else "blocked", outfits=[], constraints=q.model_dump(exclude={"prompt"}))
    if not shortlist:
        return dict(response, status="unsatisfiable", reason=cat.impossible(pool, q))

    if model:
        ids = {i for b in shortlist for i in b["ids"]}
        payload = dict(request=q.model_dump(include={"gender","budget","inclusive","shoes","occasion","structure","modest","required_categories","accessories","styles","fits"}), shortlisted_bundles=shortlist,
                       products=[director.project(i,pool[i]) for i in sorted(ids)])
        try:
            if notify:
                await notify("tool.started", name="select_bundle", attempt=1)
            raw = await asyncio.wait_for(director.choose(model, payload, {"usage":[]}), 35)
            if notify:
                await notify("tool.completed", name="select_bundle", attempt=1)
            choice = cat.Choice.model_validate_json(raw)
            if not any(set(choice.ids)==set(b["ids"]) for b in shortlist):
                raise ValueError("Selection outside shortlist")
            cat.validate(pool, q, choice)
        except ValueError as exc:
            if notify:
                await notify("validation.failed", attempt=1, violationCodes=["INVALID_SELECTION"])
            raise HTTPException(503, "Invalid Director selection") from exc
        except Exception as exc:
            if notify:
                await notify("tool.failed", name="select_bundle", attempt=1, code="PROVIDER_FAILED")
            if getattr(exc,"code",None)==429 or "RESOURCE_EXHAUSTED" in str(exc):
                raise HTTPException(429,"Gemini quota reached. Try later.") from exc
            raise HTTPException(503, "Director failed or returned an invalid selection") from exc
        choices = [choice]
    else:
        choices = []
        for b in (shortlist[:1] if notify else shortlist):
            colors = ", ".join(pool[i]["attributes"]["primary_color"] for i in b["ids"])
            choices.append(cat.Choice(ids=b["ids"], reason=f"{colors}. Ranked locally by preferences and cost."))

    for choice in choices:
        total = cat.validate(pool, q, choice)
        response["outfits"].append(dict(rank=len(response["outfits"])+1,
            total_minor=total, total_aed=total/100, currency="AED", reason=choice.reason,
            items=[_public_item(pool[i]) for i in choice.ids]))
    if notify:
        await notify("validation.passed", attempt=1, violationCodes=[])
    return dict(response, status="ok")
