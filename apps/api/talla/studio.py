"""Day 3A read-only demo catalog, user profile, and deterministic outfit recommendation API."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import catalog_lab as cat
from . import lab


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    gender: Literal["women", "men"] = "women"
    budget_aed: int = Field(default=1000, ge=50, le=20000)
    modest: bool = False
    colors: list[str] = Field(default_factory=list, max_length=10)
    fits: list[str] = Field(default_factory=list, max_length=6)
    preferred_materials: list[str] = Field(default_factory=list, max_length=6)
    sizes: dict[str, str] = Field(default_factory=dict)


class RecommendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: str = Field(min_length=3, max_length=300)
    gender: Literal["women", "men"] | None = None
    budget_aed: int | None = Field(default=None, ge=1, le=20000)
    inclusive: bool = True
    modest: bool | None = None
    shoes: bool = False
    structure: Literal["any", "separates", "dress", "abaya"] = "any"
    occasion: str = Field(default="", max_length=40)


# Reduced demo subset — clearly labeled mock/placeholder items only.
# No merchant display or AI-editing rights are claimed.
DEMO_ITEMS: dict[str, dict] = {
    "DEMO-W-001": {
        "product_id": "DEMO-W-001",
        "name": "Ivory Cotton Tie-Neck Blouse (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "women",
        "category": "shirt",
        "pricing": {"current_price_minor": 19900, "currency": "AED"},
        "attributes": {
            "primary_color": "white",
            "material": "cotton",
            "fit": "regular",
            "pattern": "solid",
            "sleeve_length": "long",
            "garment_length": "regular",
            "formality": "smart casual",
            "occasion_tags": ["office", "modest", "smart casual"],
            "coverage_tags": ["long-sleeve"],
        },
        "variants": [
            {"size": "S", "retailer_size_label": "S", "color": "white", "availability": "unknown"},
            {"size": "M", "retailer_size_label": "M", "color": "white", "availability": "unknown"},
            {"size": "L", "retailer_size_label": "L", "color": "white", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-W-002": {
        "product_id": "DEMO-W-002",
        "name": "Wide-Leg Linen Trousers (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "women",
        "category": "trousers",
        "pricing": {"current_price_minor": 24900, "currency": "AED"},
        "attributes": {
            "primary_color": "beige",
            "material": "linen",
            "fit": "wide",
            "pattern": "solid",
            "sleeve_length": None,
            "garment_length": "long",
            "formality": "smart casual",
            "occasion_tags": ["office", "modest", "summer"],
            "coverage_tags": ["full-length"],
        },
        "variants": [
            {"size": "S", "retailer_size_label": "S", "color": "beige", "availability": "unknown"},
            {"size": "M", "retailer_size_label": "M", "color": "beige", "availability": "unknown"},
            {"size": "L", "retailer_size_label": "L", "color": "beige", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-W-003": {
        "product_id": "DEMO-W-003",
        "name": "Open-Front Linen Abaya (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "women",
        "category": "abaya",
        "pricing": {"current_price_minor": 16900, "currency": "AED"},
        "attributes": {
            "primary_color": "black",
            "material": "linen",
            "fit": "relaxed",
            "pattern": "solid",
            "sleeve_length": "long",
            "garment_length": "maxi",
            "formality": "modest",
            "occasion_tags": ["modest", "family"],
            "coverage_tags": ["outer-layer"],
        },
        "variants": [
            {"size": "M", "retailer_size_label": "M", "color": "black", "availability": "unknown"},
            {"size": "L", "retailer_size_label": "L", "color": "black", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-W-004": {
        "product_id": "DEMO-W-004",
        "name": "Tailored Charcoal Blazer (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "women",
        "category": "outerwear",
        "pricing": {"current_price_minor": 23900, "currency": "AED"},
        "attributes": {
            "primary_color": "grey",
            "material": "polyester",
            "fit": "tailored",
            "pattern": "solid",
            "sleeve_length": "long",
            "garment_length": "regular",
            "formality": "office",
            "occasion_tags": ["office", "smart casual"],
            "coverage_tags": ["layer"],
        },
        "variants": [
            {"size": "S", "retailer_size_label": "S", "color": "grey", "availability": "unknown"},
            {"size": "M", "retailer_size_label": "M", "color": "grey", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-W-005": {
        "product_id": "DEMO-W-005",
        "name": "Low Leather Loafers (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "women",
        "category": "shoes",
        "pricing": {"current_price_minor": 19900, "currency": "AED"},
        "attributes": {
            "primary_color": "brown",
            "material": "leather",
            "fit": None,
            "pattern": "solid",
            "sleeve_length": None,
            "garment_length": None,
            "formality": "smart casual",
            "occasion_tags": ["office", "modest", "smart casual"],
            "coverage_tags": [],
        },
        "variants": [
            {"size": "38", "retailer_size_label": "38", "color": "brown", "availability": "unknown"},
            {"size": "39", "retailer_size_label": "39", "color": "brown", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-W-006": {
        "product_id": "DEMO-W-006",
        "name": "Pleated Satin Maxi Skirt (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "women",
        "category": "skirt",
        "pricing": {"current_price_minor": 21900, "currency": "AED"},
        "attributes": {
            "primary_color": "navy",
            "material": None,
            "fit": "flowy",
            "pattern": "solid",
            "sleeve_length": None,
            "garment_length": "maxi",
            "formality": "smart casual",
            "occasion_tags": ["modest", "smart casual", "dinner"],
            "coverage_tags": ["full-length"],
        },
        "variants": [
            {"size": "S", "retailer_size_label": "S", "color": "navy", "availability": "unknown"},
            {"size": "M", "retailer_size_label": "M", "color": "navy", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-M-001": {
        "product_id": "DEMO-M-001",
        "name": "White Linen Camp Shirt (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "men",
        "category": "shirt",
        "pricing": {"current_price_minor": 22900, "currency": "AED"},
        "attributes": {
            "primary_color": "white",
            "material": "linen",
            "fit": "regular",
            "pattern": "solid",
            "sleeve_length": "long",
            "garment_length": "regular",
            "formality": "smart casual",
            "occasion_tags": ["summer", "smart casual", "dinner"],
            "coverage_tags": ["long-sleeve"],
        },
        "variants": [
            {"size": "M", "retailer_size_label": "M", "color": "white", "availability": "unknown"},
            {"size": "L", "retailer_size_label": "L", "color": "white", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-M-002": {
        "product_id": "DEMO-M-002",
        "name": "Slim Tailored Trousers (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "men",
        "category": "trousers",
        "pricing": {"current_price_minor": 19900, "currency": "AED"},
        "attributes": {
            "primary_color": "navy",
            "material": "cotton",
            "fit": "slim",
            "pattern": "solid",
            "sleeve_length": None,
            "garment_length": "long",
            "formality": "smart casual",
            "occasion_tags": ["office", "smart casual", "dinner", "summer"],
            "coverage_tags": ["full-length"],
        },
        "variants": [
            {"size": "40", "retailer_size_label": "40", "color": "navy", "availability": "unknown"},
            {"size": "42", "retailer_size_label": "42", "color": "navy", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-M-003": {
        "product_id": "DEMO-M-003",
        "name": "Minimal Court Sneakers (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "men",
        "category": "shoes",
        "pricing": {"current_price_minor": 14900, "currency": "AED"},
        "attributes": {
            "primary_color": "white",
            "material": None,
            "fit": None,
            "pattern": "solid",
            "sleeve_length": None,
            "garment_length": None,
            "formality": "casual",
            "occasion_tags": ["casual", "smart casual", "summer"],
            "coverage_tags": [],
        },
        "variants": [
            {"size": "42", "retailer_size_label": "42", "color": "white", "availability": "unknown"},
            {"size": "43", "retailer_size_label": "43", "color": "white", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
    "DEMO-M-004": {
        "product_id": "DEMO-M-004",
        "name": "Structured Linen Jacket (Demo Placeholder)",
        "retailer": "Mock Demo Catalog",
        "gender": "men",
        "category": "outerwear",
        "pricing": {"current_price_minor": 34900, "currency": "AED"},
        "attributes": {
            "primary_color": "beige",
            "material": "linen",
            "fit": "tailored",
            "pattern": "solid",
            "sleeve_length": "long",
            "garment_length": "regular",
            "formality": "smart casual",
            "occasion_tags": ["smart casual", "dinner", "office"],
            "coverage_tags": ["layer"],
        },
        "variants": [
            {"size": "M", "retailer_size_label": "M", "color": "beige", "availability": "unknown"},
            {"size": "L", "retailer_size_label": "L", "color": "beige", "availability": "unknown"},
        ],
        "authorizationStatus": "placeholder_only",
        "vto": "blocked",
    },
}


def _public_item(item: dict) -> dict:
    return {
        "product_id": item["product_id"],
        "name": item["name"],
        "retailer": item["retailer"],
        "gender": item["gender"],
        "category": item["category"],
        "price_minor": item["pricing"]["current_price_minor"],
        "price_aed": item["pricing"]["current_price_minor"] / 100,
        "currency": "AED",
        "primary_color": item["attributes"]["primary_color"],
        "material": item["attributes"]["material"],
        "fit": item["attributes"]["fit"],
        "sleeve_length": item["attributes"]["sleeve_length"],
        "garment_length": item["attributes"]["garment_length"],
        "sizes": cat.labels(item),
        "availability": "unverified",
        "authorizationStatus": item["authorizationStatus"],
        "vto": item["vto"],
    }


def studio_routes(principal) -> APIRouter:
    router = APIRouter(prefix="/v1")
    profiles: dict[str, Profile] = {}

    @router.get("/catalog")
    def get_catalog(uid: str = Depends(principal)) -> dict:
        del uid
        return {
            "subset": "reduced_demo_placeholder",
            "mode": "mock",
            "authorized_count": 0,
            "items": [_public_item(item) for item in DEMO_ITEMS.values()],
        }

    @router.get("/profile")
    def get_profile(uid: str = Depends(principal)) -> dict:
        profile = profiles.get(uid, Profile())
        return {"uid": uid, "profile": profile.model_dump()}

    @router.put("/profile")
    def put_profile(body: Profile, uid: str = Depends(principal)) -> dict:
        profiles[uid] = body
        return {"uid": uid, "profile": body.model_dump()}

    @router.post("/outfits/recommend")
    def recommend(body: RecommendRequest, uid: str = Depends(principal)) -> dict:
        profile = profiles.get(uid, Profile())
        budget_aed = body.budget_aed if body.budget_aed is not None else profile.budget_aed
        raw_req: dict = {
            "prompt": body.prompt,
            "gender": body.gender or profile.gender,
            "budget": budget_aed * 100,
            "inclusive": body.inclusive,
            "shoes": body.shoes,
            "structure": body.structure,
            "occasion": body.occasion,
        }
        if body.modest is not None:
            raw_req["modest"] = body.modest
        try:
            base_req = cat.Request.model_validate(raw_req)
            effective = cat.apply_profile(
                base_req,
                {
                    "colors": profile.colors,
                    "fits": profile.fits,
                    "preferred_materials": profile.preferred_materials,
                    "modest": profile.modest,
                    "sizes": profile.sizes,
                },
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

        pool = cat.search(DEMO_ITEMS, effective)
        valid_bundles = cat.bundles(pool, effective)
        shortlist = valid_bundles[:5]
        if not shortlist:
            return {
                "mode": lab.mode(),
                "status": "unsatisfiable",
                "reason": cat.impossible(pool, effective),
                "outfits": [],
                "vto": "blocked",
            }

        outfits = []
        for idx, bundle in enumerate(shortlist):
            choice = cat.Choice(
                ids=bundle["ids"],
                reason=(
                    "Mock deterministic shortlist selection matching your hard constraints "
                    "and preferences. No retailer stock or VTO rights verified."
                ),
            )
            total_fils = cat.validate(pool, effective, choice)
            outfits.append(
                {
                    "rank": idx + 1,
                    "total_minor": total_fils,
                    "total_aed": total_fils / 100,
                    "currency": "AED",
                    "reason": choice.reason,
                    "items": [_public_item(pool[i]) for i in choice.ids],
                }
            )

        return {
            "mode": "mock",
            "status": "ok",
            "feasible_count": len(valid_bundles),
            "shortlist_count": len(shortlist),
            "vto": "blocked",
            "outfits": outfits,
        }

    return router
