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


class Piece(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    role: cat.Category
    garment: str = Field(default="",max_length=40)
    color: str = Field(default="",max_length=40)
    fabric: str = Field(default="",max_length=40)
    pattern: str = Field(default="",max_length=40)


class RecommendRequest(BaseModel):
    exact: list[Piece] = Field(default_factory=list,max_length=8)
    release: list[Literal["garment","color","pattern","fabric"]] = Field(default_factory=list,max_length=4)
    requested: list[cat.Category] = Field(default_factory=list,max_length=8)
    owned: list[cat.Category] = Field(default_factory=list,max_length=8)
    owned_style: str = Field(default="",max_length=100)
    full_look: bool = False
    alternatives: int = Field(default=1, ge=1, le=3)
    clear_budget: bool = False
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
        names = ("catalog", "catalog_sources")
        return _snapshot(tuple((folder / f"talla_{name}.json").stat().st_mtime_ns for name in names))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(503, "Research catalog unavailable or invalid") from error


@lru_cache(maxsize=1)
def _snapshot(revision: tuple[int, ...]) -> dict:
    return cat.read(lab.ROOT / "data" / "catalog")[0]


EXACT_FIELDS = {"garment":"garments","color":"exact_colors","fabric":"exact_fabrics","pattern":"exact_patterns"}


def interpret(body: RecommendRequest, profile: Profile) -> cat.Request:
    text = body.prompt.casefold()
    amounts = list(re.finditer(r"\b(under|below|less than|at most|up to|max(?:imum)?)\s*(?:aed\s*)?(\d+(?:\.\d{1,2})?)\b", text))
    if len(amounts) > 1 or (not amounts and re.search(r"\b(?:under|below|less than|at most|up to|aed)\b", text)):
        raise HTTPException(422, "Specify one numeric limit such as under AED 500")
    amount = amounts[0] if amounts else None
    if body.maxSpendMinor and body.budget_aed:
        raise HTTPException(422, "Use one budget")
    budget = body.maxSpendMinor or (body.budget_aed * 100 if body.budget_aed else None)
    if body.clear_budget and (budget or amount):
        raise HTTPException(422, "Choose a spending limit or no limit.")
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
    aliases.update(cat.GARMENTS)
    aliases["shirt"]="shirt"
    aliases.update({"tee":"top","t shirt":"top","sweaters":"top","blouses":"top"})
    names = sorted(set(cat.Category.__args__) | set(aliases),key=len,reverse=True)
    specs = list(body.exact)
    colors = sorted(set(OPTIONS["colors"]+["cream","ivory","red","pink","light blue","dark navy","gold","tan","mustard","light pink","chocolate brown","dark green","navy blue","light beige","deep blue","mid-blue","grey","gray"]),key=len,reverse=True)
    owned = list(body.owned)
    owned_details = []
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
            shade = next((v for v in colors if re.search(r"\b"+re.escape(v)+r"\b",before)), "")
            owned_details.append((shade+" "+match[0]).strip())
        else:
            wanted.append(name)
            kind = {"tee":"t-shirt","t shirt":"t-shirt","sweaters":"sweater","blouses":"blouse"}.get(match[0],match[0])
            if not re.search(r"\b(prefer|ideally|maybe)\b",before):
                def attribute(values: list[str]) -> str:
                    return next((v for v in values if re.search(r"\b"+re.escape(v)+r"\b",before)), "")
                specs.append(Piece(role=name, garment=kind if kind in cat.GARMENTS else "",
                                   color=attribute(colors), fabric=attribute(OPTIONS["preferred_materials"]),
                                   pattern=attribute(["striped","solid","checked"])))
    if not wanted and not body.full_look:
        wanted = [s.role for s in specs]
    owned=list(dict.fromkeys(owned))
    locked={cat.slot(c) for c in owned}
    wanted=[c for c in dict.fromkeys(wanted) if cat.slot(c) not in locked]
    full=body.full_look or mentions("full outfit|complete outfit|whole outfit|full look|separates")
    if wanted==["shoes"] and mentions("with shoes") and mentions("dinner|outfit|look"):
        full=True
    if mentions("outfit|look") and owned and not body.requested:
        full = True
    requested=list(body.requested) or ([] if full else wanted)
    requested = ["top" if c=="shirt" and (body.gender=="women" or mentions("women|woman") or (not body.gender and not mentions("men|man") and profile.gender!="men")) else c for c in requested]
    if "shirt" in body.requested:
        specs.append(Piece(role="shirt",garment="shirt"))
    if len(set(map(cat.slot,requested)))!=len(requested) or locked.intersection(map(cat.slot,requested)):
        raise HTTPException(422,"Which garments should I keep and which should I recommend?")
    occasion = ("evening" if body.occasion=="dinner" else body.occasion) or next((tag for pattern,tag in [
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
        requested=requested, owned=owned, owned_style=body.owned_style or ", ".join(owned_details)[:100],
        prompt=body.prompt, gender=body.gender or section, budget=budget,
        inclusive=True if inclusive is None else inclusive, shoes=shoes,
        modest=body.modest if body.modest is not None else mentions("modest"),
        sleeves=profile.sleeves, length=profile.length, disliked_colors=profile.disliked_colors,
        patterns=profile.patterns, retailers=profile.retailers, occasions=profile.occasions,
        required_categories=[] if requested else [c for c in wanted if c in ("trousers","skirt","jeans")],
        accessories=[c for c in (requested or wanted) if c in ("handbag","belt","accessory")],
        structure=structure, occasion=occasion, prefer_layer=mentions("layer|blazer|abaya"),
        sizes=profile.sizes, colors=profile.colors, fits=profile.fits, styles=profile.styles,
        preferred_materials=profile.preferred_materials + (["linen","cotton"] if occasion=="summer" else []))

    for spec in specs:
        role = cat.slot(spec.role)
        for key,field in EXACT_FIELDS.items():
            value = getattr(spec,key).strip()
            if value:
                table = getattr(request,field)
                if role in table and cat.normalized(table[role]) != cat.normalized(value):
                    raise HTTPException(422, "Which requirement should I use for this piece?")
                table[role] = value
    # Styling language changes this request only. Avoid treating owned pieces as new targets.
    if mentions("elegant"):
        request.styles = ["elegant", "formal"]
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
            session.turns.remember(result, fresh=True)
        return result

    return router


async def style(body: RecommendRequest, profile: Profile, model=None, *, notify=None) -> dict:
    return await select_look(interpret(body,profile),model,notify=notify,count=body.alternatives)


async def select_look(q: cat.Request, model=None, *, notify=None, locked=(), swap=None, exclude=(), history=(), count: int=1) -> dict:
    if notify:
        await notify("tool.started", name="search_catalog", attempt=1)
    pool = cat.search(snapshot(), q)
    result = cat.generate(pool, q, locked=locked, swap=swap, exclude=exclude)
    previous = set(history)
    valid = [b for b in result.candidates if tuple(sorted(b["ids"])) not in previous]
    if not valid and result.candidates and not result.limited and not swap:
        return dict(mode="adk" if model else "mock", status="unsatisfiable", outfits=[],
                    reason="I have shown all matching combinations. Would you like to change a requirement?")
    if not valid and result.limited:
        raise HTTPException(503, "Outfit search limit reached. Please narrow the request.")
    if not valid and swap:
        if q.budget and not result.candidates:
            check = q.model_copy(update={"budget": None})
            possible = cat.generate(cat.search(snapshot(), check), check, locked=locked, swap=swap, exclude=exclude)
            if possible.candidates:
                raise HTTPException(409, f"That replacement exceeds your budget limit of AED {q.budget/100:.2f}. "
                                    "Your previous look is unchanged. Would you like to change your budget or explore alternatives?")
        raise HTTPException(409,"No replacement keeps all the other pieces and meets your requirements. "
                            "Your previous look is unchanged. Which requirement would you like to revisit?")
    if not valid and exclude:
        raise HTTPException(422,"No different outfit matches those constraints.")
    shortlist = cat.shortlist(valid, pool, q)
    if notify:
        await notify("tool.completed", name="search_catalog", attempt=1, count=len(shortlist))
    mode = "adk" if model else "mock"
    response = dict(mode=mode, feasible_count=len(valid), search_limited=result.limited, shortlist_count=len(shortlist),
                    vto="personal" if lab.personal() else "blocked", outfits=[], constraints=q.model_dump(exclude={"prompt"}))
    if not shortlist:
        reason = cat.impossible(pool, q, result)
        # Describe a possible change without authorizing it or selecting a substitute.
        if len(q.exact_colors)==1 and q.exact_colors.keys()==q.garments.keys() and not pool:
            relaxed = q.model_copy(update={"exact_colors":{}})
            nearby = cat.search(snapshot(),relaxed)
            if nearby:
                item = min(nearby.values(),key=cat.price)
                reason = (f"No exact match for {next(iter(q.exact_colors.values()))} "
                          f"{next(iter(q.garments.values()))}. A possible alternative is "
                          f"{item['name']} in {item['attributes']['primary_color']}. Would you consider that colour?")
        return dict(response, status="unsatisfiable", reason=reason)

    if model:
        from . import allowance
        await allowance.reserve("DIRECTOR")
        # Keep the validated witnesses in the pool even if an individual role is crowded.
        allowed = {i for b in shortlist for i in b["ids"]}
        fixed = {cat.group(pool[i]):i for i in locked}
        by_role: dict[str,list[dict]] = {}
        for i in sorted(pool,key=lambda ref:(ref not in allowed,ref)):
            role = cat.group(pool[i])
            if swap and (i==swap[0] or (i not in locked and role!=swap[1])):
                continue
            if fixed.get(role,i)!=i:
                continue
            group = by_role.setdefault(role,[])
            if len(group)<12:
                group.append(director.project(i,pool[i]))
                allowed.add(i)
        payload = dict(request=q.model_dump(exclude={"prompt","sizes","excluded"}),
                       by_role=by_role, shortlisted_bundles=shortlist, count=count,
                       locked=list(locked), replacement_role=swap[1] if swap else None,
                       previous=sorted(previous)[-12:])
        try:
            if notify:
                await notify("tool.started", name="select_bundle", attempt=1)
            raw = await asyncio.wait_for(director.choose(model, payload, {"usage":[]}), 35)
            if notify:
                await notify("tool.completed", name="select_bundle", attempt=1)
            answer = director.Composition.model_validate_json(raw)
            choices = []
            for candidate in [answer,*answer.alternatives]:
                if len(choices) >= count:
                    break
                choice = cat.Choice(ids=candidate.ids,reason=candidate.reason)
                signature = tuple(sorted(choice.ids))
                if signature in previous or not set(choice.ids) <= allowed:
                    continue
                if swap and (not set(locked) <= set(choice.ids) or len(choice.ids)!=len(locked)+1
                             or not any(cat.group(pool[i])==swap[1] for i in choice.ids if i not in locked)):
                    continue
                try:
                    cat.validate(pool, q, choice)
                except ValueError:
                    continue
                previous.add(signature)
                choices.append(choice)
            if not choices:
                raise ValueError("No independently valid composition")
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
    else:
        choices = []
        for b in shortlist[:count]:
            colors = ", ".join(pool[i]["attributes"]["primary_color"] for i in b["ids"])
            choices.append(cat.Choice(ids=b["ids"], reason=f"{colors}. Ranked locally by preferences and cost."))

    for choice in choices:
        total = cat.validate(pool, q, choice)
        response["outfits"].append(dict(rank=len(response["outfits"])+1,
            total_minor=total, total_aed=total/100, currency="AED", reason=choice.reason,
            items=[_public_item(pool[i]) for i in choice.ids]))
    if notify:
        await notify("validation.passed", attempt=1, violationCodes=[])
    if len(choices) < count:
        response["reason"] = ("Fewer distinct looks meet all requirements." if not result.limited and len(valid)<count
                              else "I could only validate these distinct looks in this search.")
    return dict(response, status="ok")
