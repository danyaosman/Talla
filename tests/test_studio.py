from fastapi import FastAPI
from fastapi.testclient import TestClient

from talla.studio import studio_routes


def make_client(uid: str = "user-a") -> TestClient:
    app = FastAPI()
    app.include_router(studio_routes(lambda: uid))
    return TestClient(app)


def test_saved_gallery_updates_by_id_without_csv(tmp_path, monkeypatch):
    import json
    import os
    import shutil
    from talla import lab

    folder = tmp_path / "data/catalog"
    folder.mkdir(parents=True)
    for path in (lab.ROOT / "data/catalog").glob("*.json"):
        shutil.copyfile(path, folder / path.name)
    monkeypatch.setattr(lab, "ROOT", tmp_path)
    client = make_client()
    path = folder / "talla_catalog_sources.json"
    raw = json.loads(path.read_text("utf-8-sig"))
    raw["sources"].reverse()
    entry = raw["sources"][0]

    def count():
        items = client.get("/v1/catalog").json()["items"]
        return next(p["image_count"] for p in items if p["product_id"] == entry["product_id"])

    before = count()
    stamp = path.stat().st_mtime_ns + 2_000_000_000
    entry["image_urls"].append("https://example.org/new.jpg")
    path.write_text(json.dumps(raw))
    os.utime(path, ns=(stamp, stamp))
    assert count() == before + 1


def test_catalog_reports_research_snapshot_and_zero_authorized():
    client = make_client()
    res = client.get("/v1/catalog")
    assert res.status_code == 200
    data = res.json()
    assert data["subset"] == "uae_research_snapshot"
    assert data["authorized_count"] == 0
    assert len(data["items"]) == 30
    assert all(len(i["image_urls"]) == i["image_count"] for i in data["items"])
    assert all(i["authorizationStatus"] == "research_only" and i["vto"] == "blocked" for i in data["items"])


def test_profile_isolated_per_user_and_applied_to_recommendations():
    app = FastAPI()
    current = {"uid": "alice"}
    app.include_router(studio_routes(lambda: current["uid"]))
    client = TestClient(app)

    put_res = client.put(
        "/v1/profile",
        json={
            "gender": "men",
            "budget_aed": 500,
            "modest": False,
            "colors": ["white", "navy"],
            "fits": ["slim"],
            "preferred_materials": ["linen"],
            "sizes": {"shirt": "M", "trousers": "40"},
        },
    )
    assert put_res.status_code == 200

    # Different user gets default profile
    current["uid"] = "bob"
    bob = client.get("/v1/profile").json()["profile"]
    assert bob["gender"] == "women" and bob["budget_aed"] == 1000

    # Alice's profile filters her recommendations
    current["uid"] = "alice"
    rec = client.post("/v1/outfits/recommend", json={"prompt": "Smart casual dinner", "shoes": False, "structure":"separates"})
    assert rec.status_code == 200
    body = rec.json()
    assert body["status"] == "ok" and body["mode"] == "mock" and body["vto"] == "blocked"
    assert body["outfits"]
    assert all(o["total_minor"] <= 50000 for o in body["outfits"])

    # Impossible budget triggers refusal
    ref = client.post("/v1/outfits/recommend", json={"prompt": "Impossible budget", "budget_aed": 100})
    assert ref.status_code == 200
    assert ref.json()["status"] == "unsatisfiable"
    assert ref.json()["outfits"] == []


def test_director_sample(monkeypatch):
    import asyncio
    import json
    import pytest
    from fastapi import HTTPException
    from talla import catalog_director, gemini_stream, lab

    slots = []
    monkeypatch.setattr(lab, "reserve", slots.append)
    monkeypatch.setattr(catalog_director, "Gemini", lambda **kwargs: object())
    args = dict(section="men", budget_fils=50000, inclusive=False, shoes=True, occasion="dinner")
    assert gemini_stream.style_tool().function_declarations[0].name == "recommend_outfit"
    with pytest.raises(ValueError):
        asyncio.run(gemini_stream.delegate_sample({**args, "inclusive": True}, None))
    assert slots == []

    async def choose(model, payload, row):
        shortlist = payload["shortlisted_bundles"]
        assert 1 <= len(shortlist) <= 3
        assert all(b["total_fils"] < 50000 for b in shortlist)
        return json.dumps(dict(ids=shortlist[0]["ids"], reason="Test selection"))

    monkeypatch.setattr(catalog_director, "choose", choose)
    result = asyncio.run(gemini_stream.delegate_sample(args, None))
    assert slots == ["style-adk"]
    assert result["mode"] == "adk"
    assert result["outfits"][0]["total_minor"] == 45700

    async def fake(model, payload, row):
        return json.dumps(dict(ids=["FAKE"], reason="Bad selection"))

    monkeypatch.setattr(catalog_director, "choose", fake)
    with pytest.raises(HTTPException) as error:
        asyncio.run(gemini_stream.delegate_sample(args, None))
    assert error.value.status_code == 503


def test_unknown_size_and_prompt_budget():
    client = make_client()
    url = "/v1/outfits/recommend"
    prompt = "Men dinner with shoes under AED 457.01"
    assert client.post(url,json={"prompt":prompt}).json()["outfits"][0]["total_minor"] == 45700
    assert client.post(url,json={"prompt":prompt,"budget_aed":700}).status_code == 422
    assert client.put("/v1/profile",json={"sizes":{"shoes":"not listed"}}).status_code == 200
    assert client.post(url,json={"prompt":prompt}).json()["status"] == "unsatisfiable"


def test_ambiguous_limits_fail_closed():
    client = make_client()
    for prompt in ("under 500 or under 600", "under AED 499.999", "under five hundred"):
        assert client.post("/v1/outfits/recommend",json={"prompt":prompt}).status_code == 422
