"""Session regression tests with local model doubles only."""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from talla import bag, catalog_director, preview_media, shopping, studio
from talla.gemini_stream import SpokenRequest
from talla.studio import Profile, RecommendRequest, cat, snapshot
from talla.turns import Turns
from talla.preview import PreviewState


def ask(turns: Turns, text: str, **kw) -> dict:
    request = kw.pop("request", None) or RecommendRequest(prompt=text)
    return asyncio.run(turns.submit_request(str(len(turns.seen)), request, Profile(),
                                            AsyncMock(), lambda: True, **kw))


def ids(look: dict) -> set[str]:
    return {i["product_id"] for i in look["items"]}


def test_optional_fields_and_exact_delegation():
    t = Turns()
    request = SpokenRequest(section="women", shoes=True, full_look=True).request()
    r = ask(t,"",request=request)
    assert r["constraints"]["budget"] is None and not r["constraints"]["occasion"]
    assert "shoes" in {i["category"] for i in r["outfits"][0]["items"]}
    assert cat.within(9999999, studio.interpret(request, Profile(budget_aed=10)))
    old = t.current
    missing = ask(t,"cream sweater")
    assert missing["status"]=="unsatisfiable" and "cream sweater" in missing["reason"]
    assert not missing["outfits"] and missing["previous_preserved"] and t.current is old
    approved = ask(t,"",request=SpokenRequest(release=["color"]).request(),action="refine",role="top")
    assert ids(approved["outfits"][0]) == {"TALLA-W-029"}
    assert ask(t,"complete outfit with shoes under 30 AED")["status"]=="unsatisfiable"
    assert t.current is approved


def test_modest_replace_and_history():
    t = Turns()
    r = ask(t,"elegant modest outfit under 600 AED")
    first = r["outfits"][0]
    locks = {i["product_id"] for i in first["items"] if i["category"] not in cat.TOP}
    changed = ask(t,"Keep everything else but replace the top")
    assert changed["status"]=="ok"
    look = changed["outfits"][0]
    assert locks < ids(look) and ids(look)!=ids(first)
    assert changed["constraints"]["modest"] and not changed["constraints"]["inclusive"]
    assert changed["constraints"]["budget"]==60000 and look["total_minor"]<60000
    another = ask(t,"another look")
    assert ids(another["outfits"][0]) not in [ids(first),ids(look)]
    assert another["constraints"]["budget"]==60000


def test_owned_and_three_alternatives():
    t = Turns()
    first=ask(t,"I already own black trousers, recommend a top")
    assert first["constraints"]["owned"]==["trousers"]
    request=SpokenRequest(full_look=True,shoes=True,alternatives=3).request()
    r=ask(t,"",request=request,action="refine")
    assert len({tuple(sorted(ids(o))) for o in r["outfits"]})==3
    assert "black trousers" in r["constraints"]["owned_style"]
    for look in r["outfits"]:
        assert all(cat.group(i)!="bottom" for i in look["items"])
        assert sum(i["price_minor"] for i in look["items"])==look["total_minor"]
    q=ask(t,"Men dinner with shoes under AED 500")
    assert q["constraints"]["owned"]==[] and q["outfits"][0]["total_minor"]<50000


def test_director_composes_outside_references(monkeypatch):
    async def compose(model, payload, row):
        assert "by_role" in payload
        refs = {i for b in payload["shortlisted_bundles"] for i in b["ids"]}
        other = next(i["id"] for i in payload["by_role"]["top"] if i["id"] not in refs)
        return json.dumps(dict(ids=[other],reason="Independent composition"))
    monkeypatch.setattr(catalog_director,"choose",compose)
    assert ask(Turns(),"Women top",model=object())["status"]=="ok"


def test_selected_preview_to_bag(monkeypatch):
    t=Turns()
    request=SpokenRequest(section="women",requested=["top","trousers","shoes","handbag"],alternatives=3).request()
    r=ask(t,"",request=request)
    selected=t.select_rank(2)
    assert selected["version"]>r["version"]
    garments=preview_media.resolve_look(selected,2)
    assert {g.product for g in garments}==ids(r["outfits"][1])
    b=bag.empty("u")
    async def modify(command,token,active):
        assert command.action=="add" and not command.items and command.preview
        cmd=bag.Change(**command.model_dump(),bagId=b["id"],revision=b["revision"],
                       outfitId=selected["outfitId"],version=selected["version"])
        bag.modify(b,cmd,"s",selected,SimpleNamespace(enabled=False),True)
        return b
    session=AsyncMock()
    for i in range(2):
        call=SimpleNamespace(name="add_selected_outfit_to_bag",args={"preview":True},id=str(i))
        asyncio.run(shopping.deliver(session,call,SimpleNamespace(shopping=modify),AsyncMock(),lambda:True))
    assert len(b["lines"])==4 and b["subtotal"]==r["outfits"][1]["total_minor"]
    reply=session.send_tool_response.await_args.kwargs["function_responses"][0].response
    assert reply["needsSize"] and reply["subtotalFils"]==b["subtotal"]
    assert all(i["size"] is None for i in b["lines"] if len(i["options"])>1)


def test_actual_598_to_652_regression(monkeypatch):
    original = ["TALLA-W-018","TALLA-W-022","TALLA-W-028","TALLA-W-012"]
    invalid = ["TALLA-W-029",*original[1:]]
    assert sum(cat.price(snapshot()[i]) for i in invalid)==65200

    async def compose(model, payload, row):
        return json.dumps({"ids":original,"reason":"Modest separates with a layer"})
    monkeypatch.setattr(catalog_director,"choose",compose)
    t=Turns()
    first=ask(t,"Elegant modest outfit with shoes under AED 600",model=object())
    assert first["outfits"][0]["total_minor"]==59800
    # Stale model defaults must not replace the authoritative cap on a swap.
    swap=SpokenRequest(action="swap",role="top",budget_fils=100000,inclusive=True).request()
    revised=ask(t,"",request=swap,action="swap",role="top")
    assert not revised["outfits"] and revised["previous_preserved"] and t.current is first
    assert t.current["constraints"]["budget"]==60000 and not t.current["constraints"]["inclusive"]


def test_reject_noncompliant_director_outputs(monkeypatch):
    async def compose(model,payload,row):
        return json.dumps(dict(ids=["TALLA-W-029","TALLA-W-022","TALLA-W-028","TALLA-W-012"],
                               reason="Over budget"))
    monkeypatch.setattr(catalog_director,"choose",compose)
    t=Turns()
    r=ask(t,"Elegant modest outfit with shoes under AED 600",model=object())
    assert r["status"]=="failed" and not r["outfits"] and t.current is None


def test_structured_live_exact_and_ownership():
    request=SpokenRequest(section="women",requested=["top"],
        exact=[{"role":"top","garment":"sweater","color":"cream"}]).request()
    t=Turns()
    r=ask(t,"",request=request)
    assert "Brown" in r["reason"] and not r["outfits"]
    req=SpokenRequest(section="women",owned=["trousers"],owned_style="black trousers",
                      full_look=True,shoes=True).request()
    first=ask(t,"",request=req,action="new")
    assert first["outfits"]
    second=ask(t,"another")
    assert second["constraints"]["owned"]==["trousers"]
    assert all(cat.group(i)!="bottom" for i in second["outfits"][0]["items"])


def test_live_shopping_resolves_current_revision_and_mappings(monkeypatch):
    from datetime import UTC, datetime, timedelta
    from copy import deepcopy
    import pytest
    from fastapi import HTTPException
    from talla.shop_catalog import variants, digest

    t=Turns()
    request=SpokenRequest(section="women",requested=["top","trousers","shoes","handbag"],alternatives=3).request()
    ask(t,"",request=request)
    selected=t.select_rank(2)
    job=SimpleNamespace(info={"status":"completed"},output=True,
        body=SimpleNamespace(version=t.version,outfitId=selected["outfitId"],rank=2,photoId="photo"))
    session=SimpleNamespace(turns=t,uid="user",expires=datetime.now(UTC)+timedelta(minutes=1),
                            preview=PreviewState(rank=2,jobs={"one":job},photo_id="photo"))
    saved = bag.empty("user")
    class Record:
        def __init__(self,uid):
            self.bag=deepcopy(saved)
        def save(self):
            saved.update(self.bag)

    def mapping(domain,ref):
        product=snapshot()[ref]
        rows=[dict(v,gid="test/"+v["key"],productGid=ref) for v in variants(product)]
        doc=dict(id=ref,location="test",version=digest(product),variants=rows)
        return SimpleNamespace(get=lambda **kw: SimpleNamespace(to_dict=lambda:doc))

    monkeypatch.setattr(shopping,"Record",Record)
    monkeypatch.setattr(shopping,"shop",SimpleNamespace(enabled=True,location="test",domain="test",
                                                        configured=lambda:None))
    monkeypatch.setattr(bag,"mapping_ref",mapping)
    def change(command,token):
        return asyncio.run(shopping.change("user","sid",{"sid":session},command,token,None,lambda:True))
    add=bag.Action(action="add",preview=True)
    first=change(add,"key")
    assert first["subtotal"]==selected["outfits"][1]["total_minor"]
    assert change(add,"key")==first
    assert len(first["lines"])==4
    for i,line in enumerate(first["lines"]):
        if line["size"] is None:
            change(bag.Action(action="update",items=[line["category"]],size=line["options"][0]),f"size{i}")
    assert all(line["gid"] for line in saved["lines"])
    session.preview.rank=1
    with pytest.raises(HTTPException):
        change(add,"stale-preview")
    session.uid="other"
    with pytest.raises(HTTPException):
        change(add,"wrong-user")


def test_budget_swap_clarifies_without_committing():
    turns = Turns()
    look = ask(turns, "Men casual separates")
    assert look["outfits"]
    # Simulate a stricter spending cap for the next selection.
    look["constraints"]["budget"] = 1
    result = ask(turns, "Keep everything else but replace the top")
    assert turns.current is look and result["previous_preserved"]
    assert "change your budget or explore alternatives?" in result["reason"]
