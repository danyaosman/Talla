"""Profile-only checks, no provider or external writes."""
import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from talla.gemini_stream import deliver_memory, memory_tool
from talla.preferences import MemoryChange, Profile, ProfileStore
from talla.shop_catalog import database
from talla.studio import RecommendRequest, cat, interpret, snapshot, studio_routes


def test_preference_constraints_and_ranking():
    items=snapshot()
    q=interpret(RecommendRequest(prompt="Men trousers"),Profile())
    baseline=cat.bundles(cat.search(items,q),q)[0]["ids"][0]
    other=next(i for i in cat.search(items,q) if i!=baseline)
    color=cat.color_family(items[other]["attributes"]["primary_color"])
    selected=interpret(RecommendRequest(prompt="Men trousers"),Profile(colors=[color]))
    assert cat.bundles(cat.search(items,selected),selected)[0]["ids"]==[other]
    excluded=interpret(RecommendRequest(prompt="Men trousers"),Profile(disliked_colors=[color]))
    assert other not in cat.search(items,excluded)
    soft=interpret(RecommendRequest(prompt="Men shirt"),Profile(sleeves="prefer"))
    strict=interpret(RecommendRequest(prompt="Men shirt"),Profile(sleeves="require"))
    assert cat.search(items,soft)
    assert all(p["attributes"]["sleeve_length"]=="long" for p in cat.search(items,strict).values())
    saved=Profile(colors=["black"],budget_aed=500)
    one=interpret(RecommendRequest(prompt="Men navy trousers"),saved)
    assert one.colors==["navy"] and saved.colors==["black"]
    assert memory_tool().name=="style_memory"


@pytest.mark.skipif(os.getenv("TALLA_PROFILE_CHECK")!="1",reason="Local Firestore emulator only")
def test_confirmed_profile_restart_isolation_and_memory():
    uid="profile-check-"+uuid4().hex
    db=database()
    store=ProfileStore(db)
    doc=store._ref(uid)
    assert not doc.get(timeout=4,retry=None).exists
    def client(owner: str) -> TestClient:
        app=FastAPI()
        app.include_router(studio_routes(lambda:owner,profiles=ProfileStore(db)))
        return TestClient(app)
    try:
        url="/v1/profile"
        a=client(uid)
        assert a.put(url,json={"uid":"other"}).status_code==422
        body={"gender":"men","budget_aed":900,"sizes":{"shirt":"M"},"patterns":["solid"]}
        saved=a.put(url,json=body).json()["profile"]
        assert saved["revision"]==1
        assert client(uid+"-other").get(url).json()["profile"]["gender"] is None
        b=client(uid)
        assert b.get(url).json()["profile"]==saved
        assert a.put(url,json=body).status_code==409
        request=b.post("/v1/outfits/recommend",json={"prompt":"shirt under AED 500"}).json()
        assert request["outfits"] and request["constraints"]["budget"]==50000
        assert all("M" in i["sizes"] and i["gender"]=="men" for o in request["outfits"] for i in o["items"])
        def read():
            return store.get(uid,Profile())
        emit=AsyncMock()
        session=SimpleNamespace(send_tool_response=AsyncMock())
        call=SimpleNamespace(id="proposal",name="style_memory",
            args={"action":"remember","field":"colors","value":"navy"})
        asyncio.run(deliver_memory(session,call,SimpleNamespace(profile=read),emit,lambda:True))
        assert read().model_dump()==saved
        proposed=emit.await_args.kwargs["after"]
        assert b.put(url,json=proposed).status_code==200
        assert read().colors==["navy"] and read().budget_aed==900
        change=MemoryChange(action="update",field="colors",previous="navy",value="beige")
        assert b.put(url,json=change.propose(read()).model_dump()).status_code==200
        assert read().colors==["beige"]
        forget=MemoryChange(action="forget",field="colors")
        assert b.put(url,json=forget.propose(read()).model_dump()).status_code==200
        assert not read().colors and "colors" not in doc.get().to_dict()["preferences"]
        assert b.put(url,json={"revision":read().revision}).status_code==200
        assert not read().confirmed()
    finally:
        doc.delete(retry=None,timeout=4)
