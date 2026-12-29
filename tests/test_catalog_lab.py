import asyncio
from types import SimpleNamespace

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from talla import catalog_lab as cat, catalog_director as director


def test_ordered_gallery_and_first_only_reference(tmp_path, monkeypatch):
    import json
    import shutil
    from hashlib import sha256
    from PIL import Image
    from talla.studio import _public_item

    folder = tmp_path / "test"
    shutil.copytree(cat.lab.ROOT / "data" / "catalog", folder)
    source = folder / "talla_catalog_sources.json"
    raw = json.loads(source.read_text("utf-8-sig"))
    entry = raw["sources"][0]
    ref = entry["product_id"]
    urls = ["https://example.org/front", "https://example.org/back"]
    entry["image_urls"] = urls
    source.write_text(json.dumps(raw))
    items, _ = cat.read(folder)
    assert _public_item(items[ref])["image_urls"] == urls
    assert _public_item(items[ref])["vto"] == "blocked"
    entry["image_permission"] = "verified"
    source.write_text(json.dumps(raw))
    catalog = folder / "talla_catalog.json"
    data = json.loads(catalog.read_text("utf-8-sig"))
    next(p for p in data["products"] if p["product_id"] == ref)["images"]["image_reuse_permission"] = "verified"
    catalog.write_text(json.dumps(data))
    items, manifest = cat.read(folder)
    assert _public_item(items[ref])["image_urls"] == urls
    row = next(m for m in manifest if m["product_id"] == ref)
    row.update(vto="approved", external_edit="verified", visual_review="passed")
    monkeypatch.setattr(cat, "OUTPUT", tmp_path)
    path = tmp_path / "garments" / (ref + ".png")
    path.parent.mkdir()
    Image.new("RGB", (1024, 1024)).save(path)
    grant = {ref: dict(source_url=urls[0], sha256=sha256(path.read_bytes()).hexdigest())}
    assert cat.resolve_references([ref], manifest, grant) == [(ref, path)]
    grant[ref]["source_url"] = urls[1]
    with pytest.raises(ValueError, match="First image"):
        cat.resolve_references([ref], manifest, grant)


def item(
    cat_name,
    amount,
    sleeve="long",
    length="long",
    material="linen",
    variants=None,
    gender="women",
    color="white",
):
    if variants is None:
        variants = [dict(size="M", availability="unknown")]
    return dict(
        category=cat_name,
        gender=gender,
        name=cat_name,
        attributes=dict(
            primary_color=color,
            pattern="solid",
            material=material,
            formality="casual",
            coverage_tags=[],
            fit=None,
            garment_length=length,
            sleeve_length=sleeve,
        ),
        variants=variants,
        pricing=dict(current_price_minor=amount),
    )


def test_filter_validate():
    items = {"a":item("top",20000), "b":item("trousers",29999),
             "c":item("top",10000,"short"), "d":item("trousers",30001)}
    q = cat.Request(prompt="modest", gender="women", budget=50000, modest=True)
    found = cat.search(items,q)
    assert "c" not in found
    assert cat.validate(found,q,cat.Choice(ids=["a","b"],reason="test")) == 49999
    for ids in (["a","d"],["a","bad"],["a","a"],["b","c"]):
        with pytest.raises(ValueError):
            cat.validate(found,q,cat.Choice(ids=ids,reason="test"))
    q.sizes = {"top":"S"}
    assert cat.impossible(cat.search(items,q),q)
    with pytest.raises(ValueError, match="VTO unavailable"):
        cat.resolve_references(["a","b"],[dict(product_id="a",vto="blocked")],{})


def test_budget_boundaries_strict_and_inclusive():
    items = {
        "top": item("top", 20000),
        "b_49999": item("trousers", 29999),
        "b_50000": item("trousers", 30000),
        "b_50001": item("trousers", 30001),
    }
    strict_q = cat.Request(prompt="under 500", gender="women", budget=50000, inclusive=False)
    strict_pool = cat.search(items, strict_q)
    strict_bundles = [tuple(b["ids"]) for b in cat.bundles(strict_pool, strict_q)]
    assert ("top", "b_49999") in strict_bundles
    assert ("top", "b_50000") not in strict_bundles
    assert ("top", "b_50001") not in strict_bundles
    with pytest.raises(ValueError, match="Over budget"):
        cat.validate(strict_pool, strict_q, cat.Choice(ids=["top", "b_50000"], reason="exact"))

    inclusive_q = cat.Request(prompt="at most 500", gender="women", budget=50000, inclusive=True)
    inc_pool = cat.search(items, inclusive_q)
    inc_bundles = [tuple(b["ids"]) for b in cat.bundles(inc_pool, inclusive_q)]
    assert ("top", "b_49999") in inc_bundles
    assert ("top", "b_50000") in inc_bundles
    assert ("top", "b_50001") not in inc_bundles
    assert cat.validate(inc_pool, inclusive_q, cat.Choice(ids=["top", "b_50000"], reason="exact")) == 50000


def test_outfit_structures_and_hard_constraints():
    items = {
        "top": item("top", 15000, sleeve="long", material="cotton"),
        "skirt": item("skirt", 20000, length="maxi", material="linen"),
        "dress": item("dress", 35000, sleeve="long", length="long", material="silk"),
        "abaya": item("abaya", 25000, sleeve="long", length="maxi", material="linen"),
        "coat": item("outerwear", 30000, sleeve="long", length="long", material="wool"),
        "shoes": item("shoes", 12000, sleeve=None, length=None, material="leather"),
        "belt": item("belt", 5000, sleeve=None, length=None, material="leather"),
        "short_top": item("top", 10000, sleeve="short"),
        "midi_skirt": item("skirt", 10000, length="midi"),
        "unknown_mat_top": item("top", 10000, sleeve="long", material=None),
        "unknown_size_top": item("top", 10000, sleeve="long", variants=[]),
        "unavail_top": item("top", 10000, sleeve="long", variants=[dict(size="M", availability="observed_unavailable")]),
    }
    # Dress + abaya + shoes + belt
    q_abaya = cat.Request(
        prompt="abaya dress",
        gender="women",
        budget=100000,
        modest=True,
        structure="abaya",
        shoes=True,
        accessories=["belt"],
    )
    pool = cat.search(items, q_abaya)
    assert "short_top" not in pool and "midi_skirt" not in pool and "unavail_top" not in pool
    bundle_sets = [set(b["ids"]) for b in cat.bundles(pool, q_abaya)]
    assert {"dress", "abaya", "shoes", "belt"} in bundle_sets
    assert {"top", "skirt", "abaya", "shoes", "belt"} in bundle_sets
    # Missing abaya or missing shoes or missing belt rejected
    with pytest.raises(ValueError, match="Missing abaya"):
        cat.validate(pool, q_abaya, cat.Choice(ids=["dress", "shoes", "belt"], reason="no abaya"))
    with pytest.raises(ValueError, match="Missing required category"):
        cat.validate(pool, q_abaya, cat.Choice(ids=["dress", "abaya", "belt"], reason="no shoes"))
    with pytest.raises(ValueError, match="Excess layers"):
        cat.validate(pool, q_abaya, cat.Choice(ids=["dress", "abaya", "coat", "shoes", "belt"], reason="two layers"))

    # Size & material checks (unknown size and missing material rejected)
    q_strict = cat.Request(
        prompt="linen shirt M",
        gender="women",
        budget=100000,
        sizes={"top": "M"},
        materials={"top": "cotton"},
    )
    strict_pool = cat.search(items, q_strict)
    assert list(k for k, v in strict_pool.items() if v["category"] == "top") == ["top"]


class FakeStyle(BaseLlm):
    model: str = "fixture"
    calls: int = 0
    seen_payloads: list = []

    async def generate_content_async(self, llm_request, stream=False):
        self.calls += 1
        self.seen_payloads.append(llm_request.contents[-1].parts[0].text)
        text = '{"ids":["a","b"],"reason":"matching linen"}'
        if self.calls == 1:
            text = text.replace('"a"', '"phantom"')
        yield LlmResponse(content=types.Content(role="model",parts=[types.Part.from_text(text=text)]))


class BrokenStyle(BaseLlm):
    model: str = "broken"
    calls: int = 0

    async def generate_content_async(self, llm_request, stream=False):
        self.calls += 1
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part.from_text(text="not-json")]))


def test_repair_and_refusal(monkeypatch):
    monkeypatch.setattr(director.lab, "reserve", lambda *args: None)
    items = {"a":item("top",20000), "b":item("trousers",29999), "c":item("trousers",40000)}
    q = cat.Request(prompt="office",gender="women",budget=50000)
    model = FakeStyle()
    row = asyncio.run(director.evaluate(model,items,1,"B",q))
    assert row["recommendation"] and row["repairs"] == 1 and row["vto"] == "blocked"
    assert not row["fallback"] and row["shortlist_count"] == 1
    payload = director.json.loads(model.seen_payloads[0])
    assert payload["shortlisted_bundles"] == [{"ids": ["a", "b"], "total_fils": 49999}]

    # Broken structured output triggers deterministic fallback using valid bundle
    broken = BrokenStyle()
    fb_row = asyncio.run(director.evaluate(broken, items, 1, "B", q, allow_fallback=True))
    assert fb_row["recommendation"] and fb_row["fallback"] and fb_row["validation"] == "fallback"
    assert fb_row["total_aed"] == 499.99 and [s["id"] for s in fb_row["selected"]] == ["a", "b"]

    rej_row = asyncio.run(director.evaluate(broken, items, 1, "B", q, allow_fallback=False))
    assert not rej_row["recommendation"] and rej_row["validation"] == "rejected"

    q.budget = 40000
    row = asyncio.run(director.evaluate(model,items,1,"F",q))
    assert row["validation"] == "unsatisfiable" and model.calls == 2
    assert "additionalProperties" not in director.WireChoice.model_json_schema()


def test_confirmed_profile_applied_without_overriding_explicit_fields():
    q = cat.Request(prompt="dinner", gender="men", budget=80000, colors=["navy"])
    merged = cat.apply_profile(q, {"colors": ["black"], "fits": ["slim"], "sizes": {"shirt": "M"}})
    assert merged.colors == ["navy"]
    assert merged.fits == ["slim"]
    assert merged.sizes == {"shirt": "M"}


def test_evaluation_is_separate_from_runtime(tmp_path, monkeypatch):
    import shutil
    from talla import studio
    from talla.personal_catalog import urls
    from talla.shop_catalog import expected

    source = cat.lab.ROOT / "data/catalog"
    items, manifest = cat.read(source)
    assert len(cat.evaluation_examples(items)) == 12
    assert len(manifest) == len(items) == 59 and set(items) == set(urls())
    assert len(expected(items)) == 245
    folder = tmp_path / "data/catalog"
    folder.mkdir(parents=True)
    for filename in ("talla_catalog.json", "talla_catalog_sources.json"):
        shutil.copyfile(source / filename, folder / filename)
    monkeypatch.setattr(cat.lab, "ROOT", tmp_path)
    studio._snapshot.cache_clear()
    q = studio.interpret(studio.RecommendRequest(prompt="Women outfit with shoes"), studio.Profile())
    pool = cat.search(studio.snapshot(), q)
    assert len(pool) > 30
    result = asyncio.run(studio.select_look(q))
    assert result["status"] == "ok" and result["outfits"]
    assert q.budget is None and all(cat.within(o["total_minor"], q) for o in result["outfits"])
    studio._snapshot.cache_clear()


def test_bounded_search_and_locked_replacement(monkeypatch):
    from fastapi import HTTPException
    from talla import studio

    items = {f"{role}-{i}": item(role, 1000+i*100) for role in ("top","skirt","shoes")
             for i in range(80)}
    q = cat.Request(prompt="complete outfit", gender="women", budget=50000, shoes=True)
    pool = cat.search(items, q)
    result = cat.generate(pool, q)
    assert result.limited and result.steps <= cat.MAX_STEPS
    assert 3 <= len(result.candidates) <= cat.MAX_CANDIDATES
    assert result == cat.generate(dict(reversed(list(pool.items()))), q)
    assert len({b["total_fils"] for b in result.candidates}) > 10
    assert len({i for b in result.candidates for i in b["ids"] if i.startswith("top-")}) > 10
    locked = ("top-79","shoes-74")
    swap = cat.generate(pool, q, locked=locked, swap=("skirt-0","bottom"))
    assert not swap.limited and len(swap.candidates) == 79
    for b in swap.candidates:
        assert set(locked) <= set(b["ids"]) and "skirt-0" not in b["ids"]
        assert cat.validate(pool, q, cat.Choice(ids=b["ids"], reason="test")) == b["total_fils"]

    monkeypatch.setattr(cat, "MAX_STEPS", 1)
    monkeypatch.setattr(studio, "snapshot", lambda: items)
    with pytest.raises(HTTPException) as error:
        asyncio.run(studio.select_look(q))
    assert error.value.status_code == 503
    q.budget = 3000
    q.inclusive = False
    empty = cat.generate(pool, q)
    assert not empty.limited and not empty.candidates and empty.steps == 0
    assert asyncio.run(studio.select_look(q))["status"] == "unsatisfiable"


def test_budget_pruning_matches_exhaustive_small_pool():
    from itertools import product
    items = {f"{role}-{i}": item(role, 1000+i*100) for role in ("top","skirt","shoes")
             for i in range(6)}
    q = cat.Request(prompt="with shoes", gender="women", budget=3700, shoes=True, inclusive=False)
    axes = [[f"{role}-{i}" for i in range(6)] for role in ("top","skirt","shoes")]
    expected = {ids for ids in product(*axes) if sum(cat.price(items[i]) for i in ids) < q.budget}
    result = cat.generate(cat.search(items,q),q)
    assert not result.limited
    assert len(result.candidates) == len(expected)
    assert {tuple(b["ids"]) for b in result.candidates} == expected
