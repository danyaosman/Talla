"""First-image cache for the founder's internal-use catalog. No user-provided URLs."""
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import HTTPException

from . import lab
from .preview_media import MAX_BYTES, Garment, clean_image

CACHE = lab.OUT / "personal-garments"
HOSTS = {"media.mango.com","static.zara.net","static.massimodutti.net","xcdn.next.co.uk","f.nooncdn.com"}
APPROVED = "9c1af80e35480469dba5f9414a6cf63e66927d57bec4a22fdad3bf5708e1baeb"


def urls() -> dict[str,str]:
    rows = json.loads((lab.ROOT/"data/catalog/talla_catalog_sources.json").read_bytes())["sources"]
    mapping = {p["product_id"]:p["image_urls"] for p in rows}
    if hashlib.sha256(json.dumps(mapping,sort_keys=True).encode()).hexdigest()!=APPROVED:
        raise HTTPException(409,"The catalog image set changed. Confirm the new references first.")
    return {k:v[0] for k,v in mapping.items()}


def fetch(ref:str,url:str) -> tuple[str,bytes]:
    if urlsplit(url).scheme!="https" or urlsplit(url).netloc not in HOSTS:
        raise HTTPException(422,"Unexpected image source for "+ref)
    name = hashlib.sha256(url.encode()).hexdigest()
    CACHE.mkdir(parents=True,exist_ok=True)
    file = CACHE/(name+".jpg")
    try:
        if file.exists():
            data = file.read_bytes()
        else:
            with httpx.stream("GET",url,follow_redirects=False,timeout=12,trust_env=False,
                              headers={"Accept":"image/jpeg,image/png,image/webp","User-Agent":"Mozilla/5.0"}) as response:
                response.raise_for_status()
                raw = bytearray()
                for chunk in response.iter_bytes(65536):
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES:
                        raise ValueError("size")
                mime = response.headers.get("content-type","").split(";")[0].lower()
                data,size = clean_image(bytes(raw),mime)
                if min(size)<64:
                    raise ValueError("resolution")
                temp = CACHE/(uuid4().hex+".part")
                temp.write_bytes(data)
                os.replace(temp,file)
        return hashlib.sha256(data).hexdigest(),data
    except httpx.HTTPStatusError as exc:
        raise HTTPException(422,f"{ref}: retailer returned HTTP {exc.response.status_code} for the first image.") from exc
    except (OSError,ValueError,httpx.HTTPError,HTTPException) as exc:
        raise HTTPException(422,f"{ref}: first product photo unavailable ({type(exc).__name__}).") from exc


def references(garments:tuple[Garment,...]) -> list:
    approved = urls()
    result = []
    for g in garments:
        if not g.primary or g.primary!=approved.get(g.product):
            raise HTTPException(422,"No matching first photo for "+g.product)
        result.append(fetch(g.product,g.primary))
    return result


def cache_row(row:tuple[str,str]) -> str:
    try:
        return row[0]+" "+str(len(fetch(*row)[1]))
    except HTTPException as exc:
        return exc.detail


if __name__=="__main__":
    with ThreadPoolExecutor(5) as workers:
        for message in workers.map(cache_row,urls().items()):
            print(message,flush=True)
