"""FastAPI entrypoint: ``uvicorn app.main:app``."""

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.routes import analyses, chat, diseases, food, medicines, system
from app.container import Container
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_var
from app.monitoring.metrics import HTTP_SECONDS

logger = get_logger("http")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json, settings.log_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = Container.build(settings)
        app.state.container = container
        await container.startup()
        logger.info("%s %s started (%s)", settings.app_name, settings.version, settings.environment)
        try:
            yield
        finally:
            await container.shutdown()

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.version,
        description="Health tools: disease detection in scans and clinical values, medicine labels, health questions and food guides.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed = (time.perf_counter() - started) * 1000
            response.headers["X-Request-ID"] = request_id
            # Label by route template, never by raw path, so ids do not create endless time series.
            route = getattr(request.scope.get("route"), "path", "unmatched")
            HTTP_SECONDS.labels(request.method, route, response.status_code).observe(elapsed / 1000)
            if route not in {"/api/v1/health", "/metrics"}:
                logger.info("%s %s -> %d (%.1f ms)", request.method, request.url.path, response.status_code, elapsed)
            return response
        finally:
            request_id_var.reset(token)

    register_exception_handlers(app)
    for routes in (system, diseases, analyses, medicines, chat, food):
        app.include_router(routes.router, prefix="/api/v1")

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
