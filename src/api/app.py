"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from loguru import logger

from src.api.v1.auth import router as auth_router
from src.api.v1.account import router as account_router
from src.api.v1.cart import router as cart_router
from src.api.v1.chat import router as chat_router
from src.api.v1.features import router as features_router
from src.api.v1.live import router as live_router
from src.api.v1.products import router as products_router
from src.api.v1.schemas import HealthResponse
from src.core.config import settings
from src.core.logging import setup_logging

STATIC_DIR = Path(__file__).resolve().parent.parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
    logger.info("Starting E-commerce AI Agent (env={})", settings.app_env.value)

    if settings.langsmith_tracing:
        import os
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
        logger.info("LangSmith tracing enabled (project={})", settings.langsmith_project)

    yield
    logger.info("Shutting down E-commerce AI Agent")


def create_app() -> FastAPI:
    app = FastAPI(
        title="E-commerce AI Agent",
        description="Production-grade agentic customer support powered by LangGraph",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router)
    app.include_router(account_router)
    app.include_router(cart_router)
    app.include_router(chat_router)
    app.include_router(features_router)
    app.include_router(live_router)
    app.include_router(products_router)

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health() -> HealthResponse:
        return HealthResponse()

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        async def index():
            return FileResponse(str(STATIC_DIR / "index.html"))

        @app.get("/store", include_in_schema=False)
        async def store():
            return FileResponse(str(STATIC_DIR / "store.html"))

        @app.get("/product/{product_id}", include_in_schema=False)
        async def product_page(product_id: str):
            return FileResponse(str(STATIC_DIR / "product.html"))

        @app.get("/login", include_in_schema=False)
        async def login_page():
            return FileResponse(str(STATIC_DIR / "login.html"))

        @app.get("/profile", include_in_schema=False)
        async def profile_page():
            return FileResponse(str(STATIC_DIR / "profile.html"))

        @app.get("/order/{order_id}", include_in_schema=False)
        async def order_page(order_id: str):
            return FileResponse(str(STATIC_DIR / "order.html"))

        @app.get("/demo", include_in_schema=False)
        async def demo_page():
            return FileResponse(str(STATIC_DIR / "demo.html"))

        @app.get("/cart", include_in_schema=False)
        async def cart_page():
            return FileResponse(str(STATIC_DIR / "cart.html"))

        @app.get("/checkout", include_in_schema=False)
        async def checkout_page():
            return FileResponse(str(STATIC_DIR / "cart.html"))

        @app.get("/wishlist", include_in_schema=False)
        async def wishlist_page():
            return FileResponse(str(STATIC_DIR / "wishlist.html"))

        @app.get("/compare", include_in_schema=False)
        async def compare_page():
            return FileResponse(str(STATIC_DIR / "compare.html"))

    return app


app = create_app()
