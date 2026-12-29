"""Catalogue validation, constraint filtering and bounded outfit search."""
from bisect import bisect_right
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass
import json
from math import gcd
from decimal import Decimal
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field

from . import lab

OUTPUT = lab.OUT / "catalog"
TOP = {"top", "shirt"}
BOTTOM = {"trousers", "jeans", "skirt"}
OTHER = {"dress", "abaya", "outerwear", "shoes", "belt", "handbag", "accessory"}
# Header checks on the supplied snapshot only. No permission inferred.
HEAD = {"TALLA-W-001": 200, "TALLA-W-003": 403, "TALLA-M-003": 200,
        "TALLA-M-006": 200, "TALLA-M-008": 200}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def save(name, data):
    OUTPUT.mkdir(exist_ok=True, parents=True)
    (OUTPUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")


def valid_url(url):
    u = urlparse(url)
    return u.scheme == "https" and u.hostname and not u.username and " " not in url


def price(item):
    return item["pricing"]["current_price_minor"]


def labels(item):
    return [v["size"] for v in item["variants"] if v["availability"] != "observed_unavailable"]


def read(folder: Path):
    def load(name):
        return json.loads((folder / f"talla_{name}.json").read_text(encoding="utf-8-sig"))

    raw = load("catalog")
    items = {p["product_id"]: p for p in raw["products"]}
    provenance = load("catalog_sources")
    sources = provenance["sources"]
    source = {s["product_id"]: s for s in sources}
    check(raw["market"] == provenance["market"] == "AE" and raw["currency"] == "AED", "market")
    count = raw["product_count"]
    check(type(count) is int and count > 0 and len(items) == len(raw["products"]) == count, "product IDs")
    check(len(sources) == count and items.keys() == source.keys(), "sources")
    check(len({p["commerce"]["product_url"] for p in items.values()}) == count, "duplicate URL")
    manifest = []
    for ref, p in items.items():
        s, a, im = source[ref], p["attributes"], p["images"]
        url = p["commerce"]["product_url"]
        images = s["image_urls"]
        check(isinstance(images, list) and all(isinstance(u, str) and valid_url(u)
              and not u.startswith("https:///") and "\\" not in u for u in images), ref)
        primary = images[0] if images else None
        previous = im["primary_image_url"]
        im.update(primary_image_url=primary, additional_image_urls=images[1:],
                  source_permission=s.get("image_permission"), image_count=len(images))
        im["display_urls"] = images
        check(p["gender"] in ("men","women") and ref.startswith("TALLA-"+p["gender"][0].upper()+"-"), ref)
        check(p["category"] in TOP | BOTTOM | OTHER, ref)
        check(type(price(p)) is int and price(p) > 0 and p["pricing"]["currency"] == "AED", ref)
        check(p["name"] and p["retailer"] == s["retailer"] and a["primary_color"], ref)
        check(a["material"] is None or isinstance(a["material"], str), ref)
        check(url == s["product_url"] and valid_url(url), ref)
        check(p["commerce"]["availability"] in {"unknown","observed_low_stock","observed_some_sizes_available"}, ref)
        for v in p["variants"]:
            check(v["size"] and v["retailer_size_label"] and v["color"], ref)
            check(v["availability"] in {"unknown","observed_unavailable","observed_low_stock","observed_delivery_offer"}, ref)
        check(im["virtual_try_on_suitability"], ref)
        manifest.append(dict(product_id=ref, retailer=p["retailer"], name=p["name"], product_url=url,
                             image_url=im["primary_image_url"], image_urls=images,
                             local_path=None, dimensions=None, image_format="image/jpeg" if previous == primary and HEAD.get(ref)==200 else None,
                             head_status=HEAD.get(ref) if previous == primary else None, reuse=im["image_reuse_permission"],
                             source_permission=s.get("image_permission"),
                             external_edit=im["ai_editing_permission"], visual_review="not inspected",
                             snapshot_assessment=im["virtual_try_on_suitability"] if previous == primary else "needs_review", vto="blocked",
                             reason="No verified AI editing rights" + ("; no image" if not images else "")))
    return items, manifest


def evaluation_examples(items: dict) -> list[dict]:
    """Offline reference checks only. Never called from the Studio loader."""
    path = lab.ROOT / "tests/fixtures/catalog/talla_outfit_examples.json"
    outfits = json.loads(path.read_text(encoding="utf-8-sig"))["outfits"]
    check(len(outfits) == len({o["outfit_id"] for o in outfits}) == 12, "example IDs")
    examples = []
    for o in outfits:
        ids = o["product_ids"]
        check(len(ids) == len(set(ids)) and all(items[i]["gender"] == o["gender"] for i in ids), o["name"])
        total = sum(price(items[i]) for i in ids)
        check(total == o["total_price_minor"] == Decimal(str(o["total_price_aed"]))*100 and o["currency"]=="AED", o["name"])
        cats = {items[i]["category"] for i in ids}
        check("shoes" in cats and ("dress" in cats or (TOP & cats and BOTTOM & cats)), o["name"])
        examples.append(dict(name=o["name"], ids=ids, total_aed=total/100,
                             palette=[items[i]["attributes"]["primary_color"] for i in ids],
                             missing_sizes=[i for i in ids if not labels(items[i])],
                             occasion_matches=[i for i in ids if o["occasion"] in items[i]["attributes"]["occasion_tags"]]))
    return examples


Category = Literal["top","shirt","bottom","trousers","jeans","skirt","dress","outerwear",
                   "abaya","shoes","belt","handbag","accessory"]


def slot(category: str) -> str:
    return "top" if category in TOP else "bottom" if category in BOTTOM else category


class Request(BaseModel):
    requested: list[Category] = []
    owned: list[Category] = []
    garments: dict[str,str] = {}
    exact_colors: dict[str,str] = {}
    exact_patterns: dict[str,str] = {}
    exact_fabrics: dict[str,str] = {}
    owned_style: str = Field(default="",max_length=100)
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: str = Field(min_length=3)
    gender: Literal["women","men"]
    budget: int | None = Field(default=None, gt=0)
    sizes: dict[str,str] = {}
    modest: bool = False
    shoes: bool = False
    shirt: bool = False
    inclusive: bool = True
    structure: Literal["any","separates","dress","abaya"] = "any"
    accessories: list[Literal["accessory","belt","handbag"]] = Field(default_factory=list, max_length=3)
    required_categories: list[str] = []
    materials: dict[str, str] = {}
    excluded: list[str] = []
    occasion: str = ""
    colors: list[str] = []
    fits: list[str] = []
    styles: list[str] = []
    preferred_materials: list[str] = []
    prefer_layer: bool = False
    disliked_colors: list[str] = []
    patterns: list[str] = []
    retailers: list[str] = []
    occasions: list[str] = []
    sleeves: Literal["prefer","require"] | None = None
    length: Literal["prefer","require"] | None = None


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[str]
    reason: str


def scenarios(items):
    minimum = sum(min(price(p) for p in items.values() if p["gender"]=="men" and p["category"] in group)
                  for group in (TOP, BOTTOM, {"shoes"}))
    return {
        "A": Request(prompt="Elegant modest UAE family gathering. Long sleeves and long bottoms. Prefer a coordinated outer layer.",gender="women",budget=150000, modest=True, occasion="modest", prefer_layer=True),
        "B": Request(prompt="Professional comfortable Dubai office separates.",gender="women",budget=120000, structure="separates", occasion="office"),
        "C": Request(prompt="Smart casual dinner, shirt and trousers.",gender="men",budget=80000,shirt=True,occasion="smart casual"),
        "D": Request(prompt="UAE heat. Prefer documented linen or cotton. Shirt M and trousers 40.",gender="men",budget=90000,shirt=True,occasion="summer",preferred_materials=["linen","cotton"],sizes={"shirt":"M","trousers":"40"}),
        "E": Request(prompt="Coordinated casual separates with shoes.",gender="men",budget=minimum+10000,shoes=True),
        "F": Request(prompt="Complete separates and shoes below the cheapest combination.",gender="men",budget=minimum-1,shoes=True)
    }


def group(p):
    return slot(p["category"])


def within(total: int, q: Request) -> bool:
    if q.budget is None:
        return True
    return total <= q.budget if q.inclusive else total < q.budget


def color_family(value: str) -> str:
    return {"dark green":"green","dark navy":"navy","navy blue":"navy","mid-blue":"blue",
            "deep blue":"blue"}.get(value.casefold(),value.casefold())


GARMENTS = {
    "sweater":"top", "blouse":"top", "t-shirt":"top", "polo":"top", "shirt":"top",
    "cardigan":"outerwear", "overshirt":"outerwear", "blazer":"outerwear",
    "sneakers":"shoes", "loafers":"shoes", "sandals":"shoes", "chinos":"bottom",
}


def normalized(value: str) -> str:
    term = " ".join(value.casefold().replace("-", " ").split()).replace("gray", "grey")
    return {"tee":"t shirt","tshirt":"t shirt","stripe":"striped","jumper":"sweater"}.get(term,term)


def garment_type(p: dict) -> str:
    sub = normalized(p.get("subcategory", ""))
    for name, role in GARMENTS.items():
        if group(p) == role and (sub == normalized(name) or sub.endswith(" "+normalized(name))
                                 or name == "loafers" and sub == "loafer"):
            return name
    return p["category"]


def matches_exact(p: dict, q: Request) -> bool:
    role = group(p)
    a = p["attributes"]
    return ((role not in q.garments or normalized(garment_type(p)) == normalized(q.garments[role]))
            and (role not in q.exact_colors or normalized(a["primary_color"]) == normalized(q.exact_colors[role]))
            and (role not in q.exact_patterns or normalized(a.get("pattern") or "") == normalized(q.exact_patterns[role]))
            and (role not in q.exact_fabrics or f" {normalized(q.exact_fabrics[role])} " in f" {normalized(a.get('material') or '')} "))


def exact_roles(q: Request) -> set[str]:
    return set(q.garments) | set(q.exact_colors) | set(q.exact_patterns) | set(q.exact_fabrics)


def search(items, q):
    found = {}
    for ref, p in items.items():
        a, cat = p["attributes"], p["category"]
        if p["gender"] != q.gender or ref in q.excluded or not within(price(p), q):
            continue
        if not matches_exact(p,q) or group(p) in {slot(c) for c in q.owned}:
            continue
        if q.requested and not any(c in (cat,group(p)) for c in q.requested):
            continue
        if cat in {"belt", "accessory", "handbag"} and cat not in q.accessories and cat not in q.requested:
            continue
        if cat == "shoes" and not q.shoes and cat not in q.requested:
            continue
        if q.shirt and cat in TOP | BOTTOM | {"dress", "abaya"} and cat not in {"shirt", "trousers"}:
            continue
        if q.structure == "separates" and cat == "dress":
            continue
        if q.structure == "dress" and cat in TOP | BOTTOM:
            continue
        if q.disliked_colors and color_family(a["primary_color"]) in q.disliked_colors:
            continue
        if (q.modest or q.sleeves=="require") and cat in TOP | {"dress","abaya","outerwear"} and a.get("sleeve_length")!="long":
            continue
        if (q.modest or q.length=="require") and cat in BOTTOM | {"dress","abaya"} and a.get("garment_length") not in {"long","maxi"}:
            continue
        req_size = q.sizes.get(cat) or q.sizes.get(group(p))
        if req_size and req_size.upper() not in {v.upper() for v in labels(p)}:
            continue
        if p["variants"] and not labels(p):
            continue
        if cat in q.materials and q.materials[cat].casefold() not in (a.get("material") or "").casefold():
            continue
        found[ref] = p
    return found


def validate(found, q, choice):
    ids = choice.ids
    selected = {i: found[i] for i in ids if i in found}
    check(len(ids) == len(selected) == len(search(selected, q)), "Unknown, repeated or ineligible ID")
    groups = [group(found[i]) for i in ids]
    cats = {found[i]["category"] for i in ids}
    check(exact_roles(q) <= set(groups), "Missing exact garment")
    check(len(groups) == len(set(groups)), "Duplicate garment role")
    check(ids, "Empty recommendation")
    if q.requested:
        check(len(ids)==len(q.requested) and set(groups)==set(map(slot,q.requested))
              and all(c in cats or c in groups for c in q.requested),
              "Expected exactly the requested garments")
    else:
        base = (set(groups) | {slot(c) for c in q.owned}) & {"top","bottom","dress"}
        check(base in ({"top","bottom"},{"dress"}), "Incomplete full look")
    check(not {"outerwear", "abaya"} <= cats, "Excess layers")
    check(q.structure != "abaya" or "abaya" in cats, "Missing abaya")
    check(("shoes" in cats) == (q.shoes or "shoes" in q.requested) and set(q.accessories) <= cats, "Missing required category")
    check(set(q.required_categories) <= cats, "Required garment missing")
    check(set(q.materials) <= cats, "Required material missing")
    check(all(type(price(p)) is int and price(p) >= 0 for p in selected.values()), "Invalid fils")
    total = sum(price(p) for p in selected.values())
    check(within(total, q), "Over budget")
    check(choice.reason.strip(), "Missing explanation")
    return total


WEIGHTS = dict(preference=20, occasion=20, color=15, fit=10, affordability=15, owned=20)


def relevance(found: dict, ids: list[str], q: Request, weights: dict = WEIGHTS) -> float:
    """Renormalize applicable signals. Day 4 has no confirmed inventory."""
    attrs = [found[i]["attributes"] for i in ids]
    signals = {"affordability": 1 - sum(price(found[i]) for i in ids) / q.budget} if q.budget else {}

    def fraction(matches):
        return sum(bool(matches(a)) for a in attrs) / len(attrs)

    preferences = []
    if q.styles:
        def matches_style(a: dict) -> bool:
            tags={v.replace("_"," ").casefold() for v in a.get("style_tags",[])}
            if a.get("pattern")=="solid" and color_family(a.get("primary_color","")) in {
                    "black","white","off white","stone","grey","beige","navy","charcoal"}:
                tags.add("minimalist")
            return any(x.casefold() in tags for x in q.styles)
        preferences.append(fraction(matches_style))
    if q.patterns:
        preferences.append(fraction(lambda a:a.get("pattern") in q.patterns))
    if q.retailers:
        preferences.append(sum(found[i].get("retailer") in q.retailers for i in ids)/len(ids))
    if q.sleeves=="prefer":
        preferences.append(fraction(lambda a:a.get("sleeve_length")=="long"))
    if q.length=="prefer":
        preferences.append(fraction(lambda a:a.get("garment_length") in ("long","maxi")))
    if q.preferred_materials:
        preferences.append(fraction(lambda a: any(
            x.casefold() in (a.get("material") or "").casefold() for x in q.preferred_materials)))
    if q.prefer_layer:
        preferences.append(any(found[i]["category"] in {"outerwear","abaya"} for i in ids))
    if preferences:
        signals["preference"] = sum(preferences) / len(preferences)
    occasions=[q.occasion] if q.occasion else q.occasions
    if occasions:
        signals["occasion"] = fraction(lambda a: any(o in a.get("occasion_tags",[]) for o in occasions))
    if q.colors:
        signals["color"] = fraction(lambda a: any(
            color_family(x)==color_family(a["primary_color"]) for x in q.colors if x))
    if q.fits:
        signals["fit"] = fraction(lambda a: (a.get("fit") or "").casefold() in
                                  [x.casefold() for x in q.fits])
    return 0.0 if not signals else sum(weights[k]*v for k,v in signals.items()) / sum(weights[k] for k in signals)


# Bound work on partial paths as well as memory for completed candidates.
MAX_STEPS = 4096
MAX_CANDIDATES = 1024


@dataclass
class SearchResult:
    candidates: list[dict]
    steps: int = 0
    limited: bool = False


def _shapes(q: Request) -> Iterator[tuple[str, ...]]:
    if q.requested:
        yield tuple(map(slot, q.requested))
        return
    owned = set(map(slot, q.owned))
    extras = (("shoes",) if q.shoes else ()) + tuple(q.accessories)
    for base in (("top", "bottom"), ("dress",)):
        if not (owned & {"top", "bottom", "dress"}).issubset(base):
            continue
        for layer in ((), ("outerwear",), ("abaya",)):
            yield tuple(role for role in base if role not in owned) + layer + extras


def _paths(axes: list[list[tuple[int, str]]], budget: int) -> Iterator[list[str] | None]:
    """Visit only affordable prefixes. Each yield charges one search step."""
    suffix = [0] * (len(axes) + 1)
    for i in reversed(range(len(axes))):
        suffix[i] = axes[i][0][0] + suffix[i+1]
    if suffix[0] > budget:
        return

    def descend(i: int, left: int, ids: list[str], offset: int) -> Iterator[list[str] | None]:
        axis = axes[i]
        n = bisect_right(axis, left - suffix[i+1], key=lambda pair: pair[0])
        # Alternate low and high prices, rotating the start across parent branches.
        for j in range(n):
            pos = (j + offset) % n
            cost, ref = axis[pos // 2 if pos % 2 == 0 else n - 1 - pos // 2]
            path = [*ids, ref]
            if i + 1 == len(axes):
                yield path
            else:
                yield None
                yield from descend(i+1, left-cost, path, offset+j+1)

    # Interleave up to 32 first-role branches without holding the cross product.
    if len(axes) == 1:
        yield from descend(0, budget, [], 0)
        return
    axis = axes[0]
    n = bisect_right(axis, budget - suffix[1], key=lambda pair: pair[0])
    # A coprime stride samples the entire price range even in the first batch
    # and visits every index once if the search runs to completion.
    stride = max(1, n // 3)
    while gcd(stride, n) != 1:
        stride -= 1
    for start in range(0, n, 32):
        branches = deque()
        for j in range(start, min(n, start+32)):
            cost, ref = axis[(j * stride) % n]
            yield None
            branches.append(descend(1, budget-cost, [ref], j))
        yield from _interleave(branches)


def _interleave(streams: deque) -> Iterator[list[str] | None]:
    while streams:
        stream = streams.popleft()
        try:
            yield next(stream)
        except StopIteration:
            continue
        streams.append(stream)


def generate(found: dict, q: Request, *, locked=(), swap=None, exclude=()) -> SearchResult:
    """Use an eligible pool from search(). A limited result is never proof of infeasibility."""
    result = SearchResult([])
    required = set(q.required_categories) | set(q.materials) | set(q.accessories)
    if q.structure == "abaya":
        required.add("abaya")
    if q.shoes:
        required.add("shoes")
    required.update(c for c in q.requested if c != slot(c))
    exact = {slot(c): c for c in required}
    if len(exact) != len(required) or any(i not in found for i in locked):
        return result
    fixed = {group(found[i]): i for i in locked}
    if len(fixed) != len(locked):
        return result
    by_role: dict[str, list[tuple[int, str]]] = {}
    for ref, item in found.items():
        role = group(item)
        if role in exact and item["category"] != exact[role]:
            continue
        if fixed.get(role, ref) != ref or (swap and ref == swap[0]):
            continue
        by_role.setdefault(role, []).append((price(item), ref))
    for axis in by_role.values():
        axis.sort()

    streams = deque()
    for roles in _shapes(q):
        keys = set(roles)
        if not keys or len(keys) != len(roles) or not keys <= by_role.keys():
            continue
        if not exact_roles(q) <= keys or not exact.keys() <= keys or not fixed.keys() <= keys:
            continue
        if {"outerwear","abaya"} <= keys or ("shoes" in keys) != (q.shoes or "shoes" in q.requested):
            continue
        if swap and keys - fixed.keys() != {swap[1]}:
            continue
        axes = [by_role[r] for r in roles]
        ceiling = q.budget - int(not q.inclusive) if q.budget else sum(axis[-1][0] for axis in axes)
        streams.append(_paths(axes, ceiling))

    ranked = []
    omitted = set(exclude)
    for ids in _interleave(streams):
        if result.steps >= MAX_STEPS or len(ranked) >= MAX_CANDIDATES:
            result.limited = True
            break
        result.steps += 1
        if not ids or set(ids) == omitted:
            continue
        total = validate(found, q, Choice(ids=ids, reason="candidate"))
        ranked.append((relevance(found, ids, q), total, ids))
    ranked.sort(key=lambda b: (-b[0], b[1], b[2]))
    result.candidates = [dict(ids=ids, total_fils=total) for _, total, ids in ranked]
    return result


def bundles(found: dict, q: Request) -> list[dict]:
    return generate(found, q).candidates


def impossible(found: dict, q: Request, result: SearchResult | None = None) -> str | None:
    result = result or generate(found, q)
    if result.limited and not result.candidates:
        raise RuntimeError("Search incomplete; feasibility is unknown")
    if not result.candidates:
        for role in sorted(exact_roles(q)):
            if not any(group(p)==role for p in found.values()):
                spec = " ".join(x for x in (q.exact_colors.get(role), q.exact_patterns.get(role),
                                            q.exact_fabrics.get(role), q.garments.get(role,role)) if x)
                return f"No exact match for {spec} with these constraints. Would you like a different colour or garment type?"
        if not q.budget:
            return "No selection meets all the requested attributes."
        bound = "at most" if q.inclusive else "under"
        return f"No selection meets the required attributes and {bound} AED {q.budget/100:.2f}."
    return None


def shortlist(candidates: list[dict], pool: dict, q: Request) -> list[dict]:
    """Keep the best match and favor variety among similarly ranked alternatives."""
    if len(candidates) <= 3:
        return candidates
    chosen = candidates[:1]
    def styles(b: dict) -> set[str]:
        return {s for i in b["ids"] for s in pool[i]["attributes"].get("style_tags", [])}
    while len(chosen) < 3:
        used = {i for b in chosen for i in b["ids"]}
        tags = set().union(*(styles(b) for b in chosen))
        def score(b: dict) -> float:
            fresh = len(set(b["ids"]) - used) / len(b["ids"])
            distance = min(abs(b["total_fils"]-x["total_fils"]) for x in chosen) / (q.budget or max(1, b["total_fils"]))
            return (relevance(pool, b["ids"], q) + 0.08*fresh
                    + 0.04*bool(styles(b)-tags) + 0.08*distance)
        chosen.append(max((b for b in candidates if b not in chosen), key=score))
    return chosen


def apply_profile(request, confirmed=None):
    """Only caller-confirmed fields enter the request. Explicit session fields win."""
    raw = request.model_dump()
    if confirmed:
        for key in ("colors", "fits", "preferred_materials", "modest", "excluded"):
            if key in confirmed and key not in request.model_fields_set:
                raw[key] = confirmed[key]
        raw["sizes"] = {**confirmed.get("sizes", {}), **request.sizes}
    return Request.model_validate(raw)


def resolve_references(ids, manifest, approved):
    """No remote fetching. Match each approved local reference to its exact product."""
    from hashlib import sha256
    from PIL import Image
    by_id = {m["product_id"]: m for m in manifest}
    check(ids and len(ids) == len(set(ids)), "Invalid selection")
    paths = []
    for ref in ids:
        row = by_id.get(ref)
        check(row and row["vto"] == "approved" and row["external_edit"] == "verified"
              and row["reuse"] == "verified" and row["visual_review"] == "passed",
              "VTO unavailable for " + ref)
        urls = row.get("image_urls")
        grant = approved.get(ref)
        check(row.get("source_permission") == "verified" and urls and valid_url(urls[0])
              and isinstance(grant, dict) and grant.get("source_url") == urls[0] == row["image_url"],
              "First image approval required")
        path = OUTPUT / "garments" / (ref + ".png")
        check(path.is_file() and grant.get("sha256") == sha256(path.read_bytes()).hexdigest(),
              "Unapproved or mismatched garment")
        with Image.open(path) as im:
            check(im.format == "PNG" and max(im.size) >= 1024, "Invalid garment reference")
            im.verify()
        paths.append((ref,path))
    return paths


if __name__=="__main__":
    items, manifest=read(lab.ROOT/"data"/"catalog")
    save("manifest.json",manifest)
    save("references.json",evaluation_examples(items))
    report = {}
    for k, q in scenarios(items).items():
        pool = search(items, q)
        result = generate(pool, q)
        valid = result.candidates
        report[k] = dict(request=q.model_dump(), candidate_ids=list(pool),
                         feasible=len(valid), limited=result.limited, shortlist=valid[:3], refusal=impossible(pool, q, result))
        print(k, len(pool), len(valid), valid[:3])
    save("bundle-audit.json", report)
