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
from .preferences import Profile, OPTIONS, CATEGORIES


class RecommendRequest(BaseModel):
    requested: list[cat.Category] = Field(default_factory=list,max_length=8)
    owned: list[cat.Category] = Field(default_factory=list,max_length=8)
    owned_style: str = Field(default="",max_length=100)
    full_look: bool = False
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
    budget = body.maxSpendMinor or (body.budget_aed or profile.budget_aed or 1000) * 100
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
    aliases = {"pants":"trousers","pant":"trousers","trouser":"trousers","bottoms":"bottom",
               "blazer":"outerwear","jacket":"outerwear","bag":"handbag","sneakers":"shoes",
               "shoe":"shoes","shirts":"shirt","tops":"top","skirts":"skirt","tee":"top"}
    names = sorted(set(cat.Category.__args__) | set(aliases))
    owned = list(body.owned)
    wanted = []
    previous = 0
    for match in re.finditer(r"\b("+"|".join(names)+r")\b",text):
        name=aliases.get(match[0],match[0])
        before,after=text[previous:match.start()],text[match.end():]
        previous=match.end()
        if re.search(r"\b(?:without|no)\s*$",before):
            continue
        if (re.search(r"\b(?:my|own|owned|already have|wearing|wore|keep)\s+(?:\w+\s+){0,3}$",before)
            or re.match(r"\s+(?:that\s+)?i(?:'m| am| was)?\s+(?:own|wearing|already have)\b",after)):
            owned.append(name)
        else:
            wanted.append(name)
    owned=list(dict.fromkeys(owned))
    locked={cat.slot(c) for c in owned}
    wanted=[c for c in dict.fromkeys(wanted) if cat.slot(c) not in locked]
    full=body.full_look or mentions("full outfit|complete outfit|whole outfit|full look|separates")
    if wanted==["shoes"] and mentions("with shoes") and not owned and mentions("dinner|outfit|look"):
        full=True
    requested=list(body.requested) or ([] if full else wanted)
    if len(set(map(cat.slot,requested)))!=len(requested) or locked.intersection(map(cat.slot,requested)):
        raise HTTPException(422,"Which garments should I keep and which should I recommend?")
    occasion = body.occasion or next((tag for pattern,tag in [
        ("office|work|business", "office"), ("dinner|evening","evening"),
        ("summer|heat|hot","summer"), ("smart casual","smart casual"),
        ("family|modest","modest"), ("casual","casual")] if mentions(pattern)), "")
    structure = "any" if requested else body.structure
    if not requested and structure=="any":
        structure=next((k for k in ("abaya","dress","separates") if mentions(k) and k not in owned),"any")
    section = "women" if mentions("women|woman") else "men" if mentions("men|man") else profile.gender or "women"
    shoes = body.shoes
    if shoes is None:
        shoes = mentions("dinner|shoes|sneakers") and not mentions("without shoes|no shoes")
    shoes = "shoes" in requested if requested else shoes and "shoes" not in locked
    request=cat.Request(
        requested=requested, owned=owned, owned_style=body.owned_style,
        prompt=body.prompt, gender=body.gender or section, budget=budget,
        inclusive=True if inclusive is None else inclusive, shoes=shoes,
        modest=body.modest if body.modest is not None else mentions("modest"),
        sleeves=profile.sleeves, length=profile.length, disliked_colors=profile.disliked_colors,
        patterns=profile.patterns, retailers=profile.retailers, occasions=profile.occasions,
        required_categories=[] if requested else [c for c in wanted if c in ("shirt","trousers","skirt","jeans")],
        accessories=[c for c in (requested or wanted) if c in ("handbag","belt","accessory")],
        structure=structure, occasion=occasion, prefer_layer=mentions("layer|blazer|abaya"),
        sizes=profile.sizes, colors=profile.colors, fits=profile.fits, styles=profile.styles,
        preferred_materials=profile.preferred_materials + (["linen","cotton"] if occasion=="summer" else []))

    # Styling language changes this request only. Avoid treating owned pieces as new targets.
    if not owned and not mentions("without|avoid|exclude|no|not|except"):
        apply_temporary(request,text)
    return request


def apply_temporary(request: cat.Request, text: str, *, descriptor: bool=False) -> None:
    matched=False
    for key in ("colors","preferred_materials","fits","patterns","styles","retailers"):
        selected=[v for v in OPTIONS[key] if re.search(r"\b"+re.escape(v.casefold())+r"\b",text.casefold())]
        if selected:
            setattr(request,key,selected)
            matched=True
    if descriptor and not matched:
        request.styles=[text,*request.styles][:6]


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
        return {"uid": uid, "profile": profile.model_dump(), "options": OPTIONS, "categories": CATEGORIES}

    @router.put("/profile")
    def put_profile(body: Profile, uid: str = Depends(principal)) -> dict:
        profiles[uid] = body
        return {"uid": uid, "profile": body.model_dump()}

    @router.post("/outfits/recommend")
    async def recommend(body: RecommendRequest, uid: str = Depends(principal)) -> dict:
        from . import allowance
        allowance.require_verified()
        profile = await asyncio.to_thread(profiles.get,uid,Profile())
        result = await style(body, profile, model)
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
        from . import allowance
        await allowance.reserve("DIRECTOR")
        ids = {i for b in shortlist for i in b["ids"]}
        payload = dict(request=q.model_dump(include={"requested","owned","owned_style","gender","budget","inclusive","shoes","occasion","structure","modest","required_categories","accessories","styles","fits","colors","disliked_colors","preferred_materials","patterns","occasions","retailers","sleeves","length"}), shortlisted_bundles=shortlist,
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
