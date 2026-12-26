import asyncio
from types import SimpleNamespace

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from talla import catalog_lab as cat, catalog_director as director


def item(cat_name, amount, sleeve="long"):
    return dict(category=cat_name, gender="women", name=cat_name,
                attributes=dict(primary_color="white", pattern="solid", material="linen",
                                formality="casual", coverage_tags=[], fit=None,
                                garment_length="long", sleeve_length=sleeve),
                variants=[dict(size="M", availability="unknown")],
                pricing=dict(current_price_minor=amount))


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


class FakeStyle(BaseLlm):
    model: str = "fixture"
    calls: int = 0

    async def generate_content_async(self, llm_request, stream=False):
        self.calls += 1
        text = '{"ids":["a","b"],"reason":"matching linen"}'
        if self.calls == 1:
            text = text.replace('"a"', '"phantom"')
        yield LlmResponse(content=types.Content(role="model",parts=[types.Part.from_text(text=text)]))


def test_repair_and_refusal(monkeypatch):
    monkeypatch.setattr(director.lab, "reserve", lambda *args: None)
    items = {"a":item("top",20000), "b":item("trousers",29999)}
    q = cat.Request(prompt="office",gender="women",budget=50000)
    model = FakeStyle()
    row = asyncio.run(director.evaluate(model,items,1,"B",q))
    assert row["recommendation"] and row["repairs"] == 1 and row["vto"] == "blocked"
    q.budget = 40000
    row = asyncio.run(director.evaluate(model,items,1,"F",q))
    assert row["validation"] == "unsatisfiable" and model.calls == 2
    assert "additionalProperties" not in director.WireChoice.model_json_schema()
