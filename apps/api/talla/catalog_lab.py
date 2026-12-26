"""Read-only UAE snapshot adapter for the bounded lab only."""
import csv
import json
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
    sources = load("catalog_sources")["sources"]
    source = {s["product_id"]: s for s in sources}
    with (folder / "talla_catalog.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    export = {r["product_id"]: r for r in rows}
    check(raw["market"] == "AE" and raw["currency"] == "AED", "market")
    check(len(items) == len(raw["products"]) == raw["product_count"] == 30, "product IDs")
    check(len(rows) == len(sources) == 30 and items.keys() == export.keys() == source.keys(), "sources")
    check(len({p["commerce"]["product_url"] for p in items.values()}) == 30, "duplicate URL")
    manifest = []
    for ref, p in items.items():
        s, r, a, im = source[ref], export[ref], p["attributes"], p["images"]
        url = p["commerce"]["product_url"]
        images = list(filter(None, [im["primary_image_url"], *im["additional_image_urls"]]))
        check(p["gender"] in ("men","women") and ref.startswith("TALLA-"+p["gender"][0].upper()+"-"), ref)
        check(p["category"] in TOP | BOTTOM | OTHER, ref)
        check(type(price(p)) is int and price(p) > 0 and p["pricing"]["currency"] == r["currency"] == "AED", ref)
        check(int(r["price_minor"]) == price(p) == Decimal(r["price_aed"])*100, ref)
        check(all(r[k] == p[k] for k in ("gender","category","retailer","name")), ref)
        check(a["primary_color"] and a["primary_color"] == r["primary_color"], ref)
        check((a["material"] or "") == r["material"], ref)
        check(url == s["product_url"] == r["product_url"] and valid_url(url), ref)
        check(set(images) == set(s["image_urls"]) and all(map(valid_url,images)), ref)
        check(p["commerce"]["availability"] in {"unknown","observed_low_stock","observed_some_sizes_available"}, ref)
        for v in p["variants"]:
            check(v["size"] and v["retailer_size_label"] and v["color"], ref)
            check(v["availability"] in {"unknown","observed_unavailable","observed_low_stock","observed_delivery_offer"}, ref)
        check(im["virtual_try_on_suitability"] == r["virtual_try_on_status"], ref)
        manifest.append(dict(product_id=ref, retailer=p["retailer"], name=p["name"], product_url=url,
                             image_url=im["primary_image_url"], image_urls=images,
                             local_path=None, dimensions=None, image_format="image/jpeg" if HEAD.get(ref)==200 else None,
                             head_status=HEAD.get(ref), reuse=im["image_reuse_permission"],
                             external_edit=im["ai_editing_permission"], visual_review="not inspected",
                             snapshot_assessment=im["virtual_try_on_suitability"], vto="blocked",
                             reason="No verified AI editing rights" + ("; no image" if not images else "")))
    outfits = load("outfit_examples")["outfits"]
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
    return items, manifest, examples


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: str = Field(min_length=3)
    gender: Literal["women","men"]
    budget: int = Field(gt=0)
    sizes: dict[str,str] = {}
    modest: bool = False
    shoes: bool = False
    shirt: bool = False


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[str]
    reason: str


def scenarios(items):
    minimum = sum(min(price(p) for p in items.values() if p["gender"]=="men" and p["category"] in group)
                  for group in (TOP, BOTTOM, {"shoes"}))
    return {
        "A": Request(prompt="Elegant modest UAE family gathering. Long sleeves and long bottoms. Prefer a coordinated outer layer.",gender="women",budget=150000, modest=True),
        "B": Request(prompt="Professional comfortable Dubai office separates.",gender="women",budget=120000),
        "C": Request(prompt="Smart casual dinner, shirt and trousers.",gender="men",budget=80000,shirt=True),
        "D": Request(prompt="UAE heat. Prefer documented linen or cotton. Shirt M and trousers 40.",gender="men",budget=90000,shirt=True,sizes={"shirt":"M","trousers":"40"}),
        "E": Request(prompt="Coordinated casual separates with shoes.",gender="men",budget=minimum+10000,shoes=True),
        "F": Request(prompt="Complete separates and shoes below the cheapest combination.",gender="men",budget=minimum-1,shoes=True)
    }


def group(p):
    cat = p["category"]
    return "top" if cat in TOP else "bottom" if cat in BOTTOM else cat


def search(items, q):
    found = {}
    for ref,p in items.items():
        a, cat = p["attributes"], p["category"]
        if p["gender"] != q.gender or price(p)>q.budget or cat == "dress":
            continue
        if cat not in TOP | BOTTOM | {"outerwear","abaya"} and not (q.shoes and cat=="shoes"):
            continue
        if q.shirt and cat not in {"shirt","trousers","outerwear"}:
            continue
        if q.modest and ((cat in TOP and a["sleeve_length"]!="long") or
                         (cat in BOTTOM and a["garment_length"] not in {"long","maxi"})):
            continue
        if (cat in q.sizes and q.sizes[cat] not in labels(p)) or (p["variants"] and not labels(p)):
            continue
        found[ref]=p
    return found


def required(q):
    return ["top","bottom"] + (["shoes"] if q.shoes else [])


def impossible(found,q):
    costs = []
    for kind in required(q):
        options = [price(p) for p in found.values() if group(p)==kind]
        if not options:
            return f"No eligible {kind} for these constraints."
        costs.append(min(options))
    if sum(costs)>q.budget:
        return f"Cheapest eligible separates and shoes cost AED {sum(costs)/100:.2f}, over AED {q.budget/100:.2f}."


def validate(found, q, choice):
    ids = choice.ids
    check(len(set(ids))==len(ids) and set(ids)<=search(found,q).keys(), "Unknown, repeated or ineligible ID")
    groups = [group(found[i]) for i in ids]
    check(all(groups.count(k)==1 for k in required(q)), "Missing or duplicate required category")
    check(groups.count("outerwear")+groups.count("abaya")<=1, "Excess layers")
    total = sum(price(found[i]) for i in ids)
    check(total<=q.budget, "Over budget")
    check(choice.reason.strip(), "Missing explanation")
    return total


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
        path = OUTPUT / "garments" / (ref + ".png")
        check(path.is_file() and approved.get(ref) == sha256(path.read_bytes()).hexdigest(),
              "Unapproved or mismatched garment")
        with Image.open(path) as im:
            check(im.format == "PNG" and max(im.size) >= 1024, "Invalid garment reference")
            im.verify()
        paths.append((ref,path))
    return paths


if __name__=="__main__":
    items, manifest, examples=read(Path.home()/"Downloads")
    save("manifest.json",manifest)
    save("references.json",examples)
    from itertools import product
    report = {}
    for k,q in scenarios(items).items():
        pool=search(items,q)
        groups = [[i for i,p in pool.items() if group(p)==g] for g in required(q)]
        totals = [sum(price(pool[i]) for i in ids) for ids in product(*groups)]
        report[k] = dict(request=q.model_dump(), candidate_ids=list(pool),
                         count_within_budget=sum(t<=q.budget for t in totals),
                         min_aed=min(totals)/100 if totals else None)
        print(k,len(pool),q.budget,impossible(pool,q))
    save("offline.json",report)
