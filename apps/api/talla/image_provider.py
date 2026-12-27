"""Single-dispatch adapters. No real-to-mock fallback."""
import asyncio
import os
from time import monotonic
from uuid import uuid4
from decimal import Decimal

from fastapi import HTTPException
from google.genai import types

from . import lab, preview_prompt
from .preview_media import Garment, approved_images


class MockPreview:
    name = "mock"
    model = "reference-echo"

    def reserve(self, uid: str = "") -> None:
        pass

    def references(self, garments: tuple[Garment,...]) -> list:
        # No merchant pixels are fetched, simulated or submitted in rehearsal.
        return []

    async def edit(self, person: bytes, garments: tuple, images: list) -> tuple:
        await asyncio.sleep(0.4)
        return person,"image/jpeg",{},0


class NanoBanana:
    name = "gemini"
    model = lab.MODELS["IMAGE_MODEL"]
    def references(self, garments: tuple[Garment,...]) -> list:
        if lab.personal():
            from .personal_catalog import references
            return references(garments)
        return approved_images(garments)

    def reserve(self, uid: str = "") -> None:
        if lab.personal() and uid:
            lab.key()
            return
        # Exclusive slot markers survive restart. Never recycle an unknown dispatch.
        limit = min(3,int(os.getenv("VTO_PAID_SLOTS","0")))
        if not uid or uid != os.getenv("VTO_APPROVED_UID"):
            raise HTTPException(403,"This account has no paid preview authorization.")
        if os.getenv("VTO_BILLING_AND_TERMS")!="approved" or os.getenv("VTO_PERSONAL_MEDIA")!="approved":
            raise HTTPException(403,"External photo processing is not authorized.")
        if os.getenv("VTO_SPENDING")!="approved" or not limit:
            raise HTTPException(403,"No paid image allowance.")
        try:
            lab.key()
        except (ValueError,RuntimeError) as exc:
            raise HTTPException(503,"Image provider unavailable.") from exc
        for i in range(limit):
            try:
                lab.reserve("vto",i)
                return
            except FileExistsError:
                continue
        raise HTTPException(429,"No paid image requests remaining.")

    async def edit(self, person: bytes, garments: tuple, images: list) -> tuple:
        content = preview_prompt.parts(person,garments,images)
        if not images or sum(len(raw) for _,raw in images)+len(person)>14_000_000:
            raise HTTPException(422,"Unsupported reference combination or input size.")
        config = types.GenerateContentConfig(response_modalities=["IMAGE"],
            image_config=types.ImageConfig(image_size="1K",aspect_ratio="2:3"),
            candidate_count=1,
            http_options=types.HttpOptions(timeout=150000, retry_options=types.HttpRetryOptions(attempts=1)))
        start, rid = monotonic(), uuid4().hex
        try:
            client = lab.client()
            async with client.aio as api:
                lab.record("image_dispatch",start,request=rid,model=self.model)
                result = await api.models.generate_content(model=self.model,contents=content,config=config)
        except Exception as exc:
            lab.record("image_error",start,request=rid,**lab.diagnostic(exc))
            code = getattr(exc,"code",None)
            if isinstance(exc,TimeoutError) or "timeout" in type(exc).__name__.lower():
                raise TimeoutError from exc
            if code==429:
                zero = "limit: 0" in str(exc).lower()
                raise HTTPException(429,"No model quota." if zero else "Provider rate limit reached.") from exc
            reasons = {400:"Google rejected the reference images or generation settings.",
                       401:"Google rejected the API key.",402:"Check Google billing credits.",
                       403:"Google denied access to this image model.",404:"Image model unavailable.",
                       503:"Google image generation is temporarily unavailable."}
            if isinstance(code,int):
                raise HTTPException(502,f"Gemini {code}. "+reasons.get(code,"Image generation failed.")) from exc
            raise HTTPException(502,"Gemini connection failed ("+type(exc).__name__+"). The request may have been billed.") from exc
        finishes = [getattr(c.finish_reason,"value",None) for c in result.candidates or []]
        lab.record("image_response",start,request=rid,finish=finishes)
        if getattr(getattr(result,"prompt_feedback",None),"block_reason",None) or any(
            any(term in str(c.finish_reason) for term in ("SAFETY","PROHIBITED","BLOCKLIST"))
            for c in result.candidates or []):
            raise HTTPException(403,"Image provider safety rejection.")
        parts = [p for c in result.candidates or [] for p in getattr(c.content,"parts",None) or []]
        outputs = [p.inline_data for p in (parts or result.parts or [])
                   if p.inline_data and not p.thought and (p.inline_data.mime_type or "").startswith("image/")]
        if len(outputs)!=1 or not outputs[0].data:
            raise HTTPException(502,"Gemini returned no single usable image ("+str(next(iter(finishes),None) or "empty response")+").")
        usage = result.usage_metadata
        counts = {key:getattr(usage,key,None) or 0 for key in
                  ("prompt_token_count","thoughts_token_count","candidates_token_count","total_token_count")}
        estimated = Decimal("0.0336") + (counts["prompt_token_count"]*Decimal("1.50")
                    + counts["thoughts_token_count"]*Decimal("7.50"))/1000000
        lab.record("image_result",start,request=rid,usage=counts,estimatedUsd=float(estimated))
        if outputs[0].data == person:
            raise HTTPException(502,"Image provider returned the original reference.")
        return outputs[0].data,outputs[0].mime_type,counts,float(estimated)


def image_provider() -> MockPreview | NanoBanana:
    provider = os.getenv("VTO_PROVIDER","mock")
    if provider=="mock":
        return MockPreview()
    if provider=="gemini":
        return NanoBanana()
    raise ValueError("Unsupported preview provider")
