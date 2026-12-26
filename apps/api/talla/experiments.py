"""An isolated ADK experiment and three reference edits. No production catalog."""
import asyncio
import io
import sys
from time import monotonic

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.models import Gemini
from google.adk.runners import InMemoryRunner
from google.genai import types
from PIL import Image, ImageDraw
from pydantic import BaseModel, ConfigDict

from . import lab

REQUEST = {"occasion": "dinner", "size": "M", "under_fils": 50000}
ITEMS = {"rose": ("dress", "M", 28000), "gold": ("shoes", "M", 15000),
         "silk": ("dress", "L", 9000), "pearl": ("shoes", "M", 22000)}


def search(size: str) -> dict:
    """Return synthetic items with category, size and price in fils."""
    return {k: v for k, v in ITEMS.items() if v[1] == size}


class Outfit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dress: str
    shoes: str


def validate(choice: Outfit, returned: dict) -> int:
    total = 0
    for category, ref in choice.model_dump().items():
        if ref not in returned or ref not in ITEMS:
            raise ValueError("Unknown product")
        kind, size, price = ITEMS[ref]
        if kind != category or size != REQUEST["size"]:
            raise ValueError("Invalid size or category")
        total += price
    if total >= REQUEST["under_fils"]:
        raise ValueError("Budget exceeded")
    return total


async def director(model, report=lab.record) -> int:
    start = monotonic()
    retrieved = {}

    def search_catalog(size: str) -> dict:
        """Search the test catalog once by exact size."""
        if retrieved:
            raise ValueError("Duplicate search")
        retrieved.update(search(size))
        report("catalog_search", start, candidates=len(retrieved))
        return retrieved

    agent = Agent(name="style_director", model=model, tools=[search_catalog],
                  instruction="Call search_catalog once. Choose a matching coordinated dress "
                  "and shoes strictly under budget. Respond only with raw JSON containing "
                  "dress and shoes as string IDs. No markdown.",
                  generate_content_config=types.GenerateContentConfig(max_output_tokens=512))
    runner = InMemoryRunner(agent=agent, app_name="feasibility")
    session = await runner.session_service.create_session(app_name="feasibility", user_id="fixture")
    import json
    msg = types.Content(role="user", parts=[types.Part.from_text(text=json.dumps(REQUEST))])
    async with runner:
        async for event in runner.run_async(user_id="fixture", session_id=session.id,
                                            new_message=msg, run_config=RunConfig(max_llm_calls=2)):
            if event.usage_metadata:
                report("reasoning_usage", start, usage=event.usage_metadata.model_dump(mode="json"))
            if event.is_final_response() and event.content:
                if not retrieved:
                    report("selection_rejected", start, reason="missing_catalog_results")
                    raise ValueError("Missing catalog results")
                choice = Outfit.model_validate_json("".join(p.text or "" for p in event.content.parts))
                try:
                    total = validate(choice, retrieved)
                except ValueError as exc:
                    report("selection_rejected", start, reason=str(exc))
                    raise
                report("validated", start, ids=choice.model_dump(), total=total)
                return total
    raise ValueError("Missing final response")


def references() -> list[bytes]:
    # Procedural, clothed adult mannequin and flat garment swatches.
    result = []
    for index in range(4):
        im = Image.new("RGB", (512, 768), "#ebe4db")
        d = ImageDraw.Draw(im)
        if index == 0:
            d.ellipse((201,34,311,180), fill="#34231e")
            d.rectangle((236,135,276,184), fill="#ab7454")
            d.ellipse((214,53,298,155), fill="#c18e70")
            for x in (237,275):
                d.ellipse((x-4,96,x+4,101), fill="black")
            d.arc((239,112,273,136), 15,165,fill="#7a2830",width=3)
            for x, end in [(190,143),(322,369)]:
                d.line((x,190,end,430), fill="#c18e70",width=36)
                d.ellipse((end-18,400,end+18,451),fill="#c18e70")
            d.polygon([(185,330),(327,330),(342,706),(270,706),(256,437),
                       (242,706),(170,706)],fill="#454550")
            d.polygon([(175,178),(337,178),(352,278),(317,263),(330,355),
                       (182,355),(195,263),(160,278)],fill="#ffffff")
            for x in [200,310]:
                d.ellipse((x-42,690,x+42,730),fill="#31262a")
        elif index == 2:
            d.polygon([(170,122),(342,122),(440,662),(72,662)],fill="#26375c")
            for x in range(190,330,28):
                d.line((x,145,256+(x-256)*2,660),fill="#586783",width=4)
        else:
            d.polygon([(150,180),(362,180),(470,390),(382,435),(350,376),
                       (370,565),(142,565),(162,376),(130,435),(42,390)],
                      fill="#97304c" if index == 1 else "#167867")
            d.polygon([(206,179),(306,179),(256,258)], fill="#ebe4db")
            for y in range(293,554,42):
                d.line((165,y,347,y), fill="#fff3da", width=7)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        result.append(buf.getvalue())
    return result


def save_image(result, target):
    data = next((p.inline_data.data for p in result.parts or []
                 if p.inline_data and p.inline_data.data), None)
    if not data:
        raise ValueError("No image")
    with Image.open(io.BytesIO(data)) as image:
        image.save(target, format="PNG")


async def edit(api, index: int, refs: list[bytes]):
    start = monotonic()
    parts = [types.Part.from_text(text="Create a realistic full-length studio outfit preview "
             "of the clothed adult mannequin in reference 1. Preserve the same face, proportions, "
             "skin tone and pose. Replace only the shown garments using the remaining references. "
             "Preserve the exact stripes, pleats, cuts and colors.")]
    for i in [(0,1), (0,1,2), (0,3,2)][index]:
        parts.append(types.Part.from_bytes(data=refs[i], mime_type="image/png"))
    config = types.GenerateContentConfig(response_modalities=["IMAGE"],
        image_config=types.ImageConfig(image_size="1K", aspect_ratio="2:3"),
        max_output_tokens=4096)
    lab.reserve("image", index)
    result = await api.models.generate_content(model=lab.MODELS["IMAGE_MODEL"],
                                                contents=parts, config=config)
    lab.record("image_response", start, slot=index, usage=(
        result.usage_metadata.model_dump(mode="json") if result.usage_metadata else None))
    save_image(result, lab.OUT / f"preview-{index}.png")


async def run(kind: str):
    start = monotonic()
    try:
        lab.OUT.mkdir(exist_ok=True)
        refs = references()
        for i, ref in enumerate(refs):
            (lab.OUT / f"reference-{i}.png").write_bytes(ref)
        if kind == "fixtures":
            return
        api = lab.client()
        async with api.aio as aio:
            if kind == "preflight":
                missing = []
                for name in lab.MODELS.values():
                    try:
                        info = await aio.models.get(model=name)
                    except Exception as exc:
                        lab.record("metadata", start, model=name, **lab.diagnostic(exc))
                        missing.append(name)
                        continue
                    if info.name != "models/" + name:
                        raise ValueError("Unexpected provider model")
                    print(info.name, info.supported_actions)
                if missing:
                    raise SystemExit("No metadata for " + ", ".join(missing))
            elif kind == "director":
                model = Gemini(model=lab.MODELS["REASONING_MODEL"], client=api,
                               use_interactions_api=False)
                lab.reserve("director")
                await asyncio.wait_for(director(model), 60)
            elif kind in ("image-0", "image-1", "image-2"):
                await asyncio.wait_for(edit(aio, int(kind[-1]), refs), 90)
            elif kind == "images":
                for i in range(3):
                    await asyncio.wait_for(edit(aio, i, refs), 90)
            else:
                raise ValueError("Unknown experiment")
    except Exception as exc:
        lab.record(kind, start, **lab.diagnostic(exc))
        raise SystemExit(lab.failure(exc)) from None


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
