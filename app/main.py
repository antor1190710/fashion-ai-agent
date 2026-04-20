"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.agent import Agent
from app.catalog import Catalog
from app.config import get_settings
from app.db import init_db
from app.ollama_client import OllamaClient
from app.routes import admin as admin_routes
from app.routes import webhook as webhook_routes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    catalog = Catalog.load()
    ollama = OllamaClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=settings.ollama_temperature,
    )
    app.state.agent = Agent(settings=settings, catalog=catalog, ollama=ollama)
    logger.info(
        "Agent ready: shop=%s model=%s catalog_items=%d",
        settings.shop_name,
        settings.ollama_model,
        len(catalog.all()),
    )
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Fashion AI Agent",
        version="0.1.0",
        description="Bengali Messenger AI agent for fashion businesses.",
        lifespan=lifespan,
    )
    app.include_router(webhook_routes.router)
    app.include_router(admin_routes.router)

    @app.get("/", response_class=HTMLResponse)
    async def index() -> str:
        s = get_settings()
        return (
            f"<h1>{s.shop_name} — AI Agent</h1>"
            f"<p>স্ট্যাটাস: চালু আছে ✅</p>"
            f"<p>মডেল: <code>{s.ollama_model}</code></p>"
            f"<ul>"
            f"<li><a href='/admin/orders?token={s.admin_token}'>অর্ডার ড্যাশবোর্ড</a></li>"
            f"<li><a href='/healthz'>Health</a></li>"
            f"<li><a href='/docs'>API Docs</a></li>"
            f"</ul>"
        )

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    return app


app = create_app()
