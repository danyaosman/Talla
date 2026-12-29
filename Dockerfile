FROM python:3.12-slim AS deps
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

FROM python:3.12-slim
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONPATH=/srv/apps/api PYTHONDONTWRITEBYTECODE=1
COPY --from=deps /srv/.venv .venv
COPY apps/api/talla/*.py apps/api/talla/
COPY data/catalog/talla_catalog.json data/catalog/talla_catalog_sources.json data/catalog/
USER 65532:65532
RUN python -c "from talla.personal_catalog import urls; from talla.shop_catalog import snapshot,expected; from talla.gemini_stream import bridge; assert {k for k,p in snapshot().items() if p['images']['primary_image_url']} == set(urls()) and expected(snapshot())"
CMD ["uvicorn","talla.main:app","--host","0.0.0.0","--port","8080","--workers","1","--no-access-log","--ws-max-size","1048576"]
