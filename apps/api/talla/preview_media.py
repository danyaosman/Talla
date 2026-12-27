"""Private image boundaries. No HTTP retrieval or browser-supplied garment data."""
import io
import json
import os
from dataclasses import dataclass
from hashlib import sha256

from fastapi import HTTPException
from PIL import Image, ImageOps

from . import catalog_lab as cat, lab
from .studio import snapshot

MAX_BYTES = min(8 * 1024**2, int(os.getenv("VTO_UPLOAD_BYTES", 8 * 1024**2)))
MAX_GARMENTS = min(10, int(os.getenv("VTO_GARMENTS", "6")))
FORMATS = {"image/jpeg":"JPEG", "image/png":"PNG", "image/webp":"WEBP"}


def clean_image(raw: bytes, mime: str, *, output: bool = False) -> tuple[bytes, tuple[int,int]]:
    if len(raw) > (16 * 1024**2 if output else MAX_BYTES):
        raise HTTPException(413, "Image exceeds the file size limit.")
    if mime not in FORMATS:
        raise HTTPException(422, "Use a JPEG, PNG or WebP image.")
    try:
        with Image.open(io.BytesIO(raw), formats=[FORMATS[mime]]) as check:
            if max(check.size) > 8192 or check.width * check.height > 16_000_000:
                raise HTTPException(422, "Use an image up to 16 megapixels and 8192 pixels per side.")
            if getattr(check, "is_animated", False):
                raise HTTPException(422, "Choose a single still photograph.")
            check.verify()
        with Image.open(io.BytesIO(raw), formats=[FORMATS[mime]]) as source:
            source.load()
            im = ImageOps.exif_transpose(source).convert("RGB")
            im.thumbnail((2048,2048), Image.Resampling.LANCZOS)
            im.info.clear()
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=95, subsampling=0)
            return buf.getvalue(), im.size
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Image is corrupted or does not match its MIME type.") from exc


@dataclass(frozen=True)
class Garment:
    product: str
    variant: str | None
    metadata: str
    primary: str | None


def resolve_look(result: dict, rank: int) -> tuple[Garment,...]:
    look = next((o for o in result["outfits"] if o["rank"] == rank), None)
    if not look:
        raise HTTPException(409, "Choose a current look.")
    items = snapshot()
    q = cat.Request(prompt="validated outfit", **result["constraints"])
    ids = [i["product_id"] for i in look["items"]]
    try:
        total = cat.validate(items,q,cat.Choice(ids=ids, reason="preview"))
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, "Outfit no longer valid. Request a new look.") from exc
    if total != look["total_minor"]:
        raise HTTPException(409, "Outfit prices changed. Request a new look.")
    if len(ids) > MAX_GARMENTS:
        raise HTTPException(422, "Too many garment references. Choose a smaller outfit.")
    garments = []
    for selected in look["items"]:
        ref = selected["product_id"]
        p = items[ref]
        a = p["attributes"]
        size = q.sizes.get(p["category"]) or q.sizes.get(cat.group(p))
        variant = selected.get("variantId")
        if selected["primary_color"] != a["primary_color"] or selected["price_minor"] != cat.price(p):
            raise HTTPException(409, "Product changed. Refresh the outfit.")
        matches = [v for v in p["variants"] if v["availability"] != "observed_unavailable"
                   and (not size or v["size"] == size) and v["color"].casefold() == a["primary_color"].casefold()
                   and (not variant or v["retailer_variant_id"] == variant)]
        if (variant or size) and not matches:
            raise HTTPException(409, "Variant unavailable for " + ref)
        if size and len(matches) == 1:
            variant = matches[0]["retailer_variant_id"]
        meta = {k:a.get(k) for k in ("primary_color","pattern","garment_length","coverage_tags",
                                      "sleeve_length","neckline","silhouette")}
        meta.update(productId=ref, variantId=variant, category=p["category"],name=p["name"])
        if a.get("material_verified") is True:
            meta["material"] = a.get("material")
        garments.append(Garment(ref,variant,json.dumps(meta,sort_keys=True),p["images"]["primary_image_url"]))
    order = {"outerwear":2,"abaya":2,"shoes":3,"handbag":4,"belt":4}
    return tuple(sorted(garments,key=lambda g:order.get(items[g.product]["category"],1)))


def approved_images(garments: tuple[Garment,...]) -> list[tuple[str,bytes]]:
    """A reviewed private manifest binds product, color, variant, URL and file hash."""
    path = cat.OUTPUT / "approvals.json"
    grants = json.loads(path.read_text("utf8")) if path.is_file() else {}
    _, manifest, _ = cat.read(lab.ROOT / "data/catalog")
    rows = {m["product_id"]:m for m in manifest}
    images = []
    missing = []
    for g in garments:
        row = rows[g.product]
        grant = grants.get(g.product,{})
        if not (grant.get("merchant") == "verified" and grant.get("visual_review") == "passed"
                and grant.get("view") in {"garment_only","on_model_approved"}
                and grant.get("variantId","missing") == g.variant
                and grant.get("color") == json.loads(g.metadata)["primary_color"]
                and row["image_url"] == g.primary and g.primary):
            missing.append(g.product)
            continue
        row.update(vto="approved",visual_review="passed")
        try:
            _, file = cat.resolve_references([g.product],[row],grants)[0]
            raw = file.read_bytes()
            if sha256(raw).hexdigest() != grant["sha256"]:
                raise ValueError
            images.append((grant["sha256"],clean_image(raw,"image/png")[0]))
        except (OSError,ValueError,HTTPException,KeyError):
            missing.append(g.product)
    if missing:
        raise HTTPException(403,"Missing suitable, editing-approved photos for " + ", ".join(missing))
    return images
