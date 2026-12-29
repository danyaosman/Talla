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
    assert len(data["items"]) == 59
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
    assert bob["gender"] is None and bob["budget_aed"] is None

    # Alice's profile filters her recommendations
    current["uid"] = "alice"
    rec = client.post("/v1/outfits/recommend", json={"prompt": "Smart casual dinner", "shoes": False, "structure":"separates"})
    assert rec.status_code == 200
    body = rec.json()
    assert body["status"] == "ok" and body["mode"] == "mock" and body["vto"] == "blocked"
    assert body["outfits"]
    assert body["constraints"]["budget"] is None
    assert body["constraints"]["gender"] == "men" and body["constraints"]["colors"] == ["white","navy"]

    # Impossible budget triggers refusal
    ref = client.post("/v1/outfits/recommend", json={"prompt": "Impossible budget", "budget_aed": 100})
    assert ref.status_code == 200
    assert ref.json()["status"] == "unsatisfiable"
    assert ref.json()["outfits"] == []


def test_director_sample(monkeypatch):
    import asyncio
    import json
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from talla import catalog_director, gemini_stream, lab
    from talla.studio import Profile
    from talla.turns import Turns

    slots = []
    monkeypatch.setattr(lab, "reserve", slots.append)
    monkeypatch.setattr(catalog_director, "Gemini", lambda **kwargs: object())
    args = dict(section="men", budget_fils=50000, inclusive=False, shoes=True, occasion="dinner")
    assert gemini_stream.style_tool().function_declarations[0].name == "submit_request"

    def dispatch(patch):
        state = SimpleNamespace(profile=Profile, turns=Turns())
        session = AsyncMock()
        emit = AsyncMock()
        call = SimpleNamespace(id="tool1", args=patch, name="submit_request")
        asyncio.run(gemini_stream.deliver_selection(session,call,None,state,emit,lambda:True))
        response = session.send_tool_response.call_args.kwargs["function_responses"][0].response
        return state.turns.current, response, [c.args[0] for c in emit.await_args_list]

    assert dispatch({**args, "inclusive":True})[1]["status"] == "rejected"
    assert slots == []

    async def choose(model, payload, row):
        shortlist = payload["shortlisted_bundles"]
        assert 1 <= len(shortlist) <= 3
        assert all(b["total_fils"] < 50000 for b in shortlist)
        assert "sizes" not in payload["request"]
        return json.dumps(dict(ids=shortlist[0]["ids"], reason="Test selection"))

    monkeypatch.setattr(catalog_director, "choose", choose)
    result, response, events = dispatch(args)
    assert slots == ["style-adk"]
    assert result["mode"] == "adk" and result["version"] == 1
    assert result["outfits"][0]["total_minor"] == 36800
    assert response["looks"][0]["total_aed"] == 368
    assert events.index("validation.passed") < events.index("outfit.ready")

    async def fake(model, payload, row):
        return json.dumps(dict(ids=["FAKE"], reason="Bad selection"))

    monkeypatch.setattr(catalog_director, "choose", fake)
    result, response, events = dispatch(args)
    assert result is None and response["status"] == "failed"
    assert "validation.failed" in events and "outfit.ready" not in events


def test_unknown_size_and_prompt_budget():
    client = make_client()
    url = "/v1/outfits/recommend"
    prompt = "Men dinner with shoes under AED 457.01"
    assert client.post(url,json={"prompt":prompt}).json()["outfits"][0]["total_minor"] == 36800
    assert client.post(url,json={"prompt":prompt,"budget_aed":700}).status_code == 422
    assert client.put("/v1/profile",json={"sizes":{"shoes":"not listed"}}).status_code == 200
    assert client.post(url,json={"prompt":prompt}).json()["status"] == "unsatisfiable"


def test_ambiguous_limits_fail_closed():
    client = make_client()
    for prompt in ("under 500 or under 600", "under AED 499.999", "under five hundred"):
        assert client.post("/v1/outfits/recommend",json={"prompt":prompt}).status_code == 422


def test_stale_and_interrupted_director_cannot_publish(monkeypatch):
    import asyncio
    import json
    from unittest.mock import AsyncMock
    from talla import catalog_director
    from talla.studio import Profile, RecommendRequest
    from talla.turns import Turns

    async def scenario(cancel):
        started, release = asyncio.Event(), asyncio.Event()
        async def delayed(model, payload, row):
            started.set()
            await release.wait()
            return json.dumps(dict(ids=payload["shortlisted_bundles"][0]["ids"], reason="ok"))

        monkeypatch.setattr(catalog_director, "choose", delayed)
        turns, emit = Turns(), AsyncMock()
        task = asyncio.create_task(turns.submit_request(
            "t", RecommendRequest(prompt="Men dinner under AED 500"), Profile(),
            emit, lambda: True, model=object()))
        await asyncio.wait_for(started.wait(), 2)
        if cancel:
            task.cancel()
        else:
            turns.version += 1
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        assert turns.current is None and turns.running is None
        assert not any(c.args[0]=="outfit.ready" for c in emit.await_args_list)

    asyncio.run(scenario(True))
    asyncio.run(scenario(False))


def test_dinner_defaults_to_shoes_and_never_buys_an_owned_bag():
    client = make_client()
    url = "/v1/outfits/recommend"
    barefoot=client.post(url, json={"prompt":"Dinner without shoes"}).json()
    assert barefoot["outfits"] and all(i["category"]!="shoes" for o in barefoot["outfits"] for i in o["items"])
    result = client.post(url, json={"prompt":"Men dinner under AED 500. I already own this handbag."}).json()
    assert result["outfits"]
    for look in result["outfits"]:
        roles = {item["category"] for item in look["items"]}
        assert "shoes" in roles and "handbag" not in roles
        assert look["total_minor"] < 50000
