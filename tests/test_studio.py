from fastapi import FastAPI
from fastapi.testclient import TestClient

from talla.studio import studio_routes


def make_client(uid: str = "user-a") -> TestClient:
    app = FastAPI()
    app.include_router(studio_routes(lambda: uid))
    return TestClient(app)


def test_catalog_reports_research_snapshot_and_zero_authorized():
    client = make_client()
    res = client.get("/v1/catalog")
    assert res.status_code == 200
    data = res.json()
    assert data["subset"] == "uae_research_snapshot"
    assert data["authorized_count"] == 0
    assert len(data["items"]) == 30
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
