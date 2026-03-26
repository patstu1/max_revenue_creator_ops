import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.database import AsyncSessionLocal
from app.limiter import limiter
import app.metrics_business  # noqa: F401 — register business Prometheus counters
from app.middleware.request_logging import RequestLoggingMiddleware
from app.routes import api_router
from app.routes.health import router as health_router
from app.services.alerting_service import notify_incident
from app.services.provider_registry import validate_provider_requirements

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer()
        if settings.DEBUG
        else structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(0),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

app = FastAPI(
    title=settings.APP_NAME,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Correlation-ID"],
)
app.add_middleware(RequestLoggingMiddleware)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.on_event("startup")
async def startup_provider_config_validation() -> None:
    """
    Validate critical provider config and publish safety at startup.
    Production must never boot with simulation-only publishing.
    """
    logger = structlog.get_logger()
    if settings.is_production:
        if not settings.REVENUE_LOOP_PUBLISHING_REQUIRE_REAL:
            raise RuntimeError("Production requires REVENUE_LOOP_PUBLISHING_REQUIRE_REAL=true")
        if not (settings.REVENUE_LOOP_PUBLISHER_WEBHOOK_URL or "").strip():
            raise RuntimeError("Production requires REVENUE_LOOP_PUBLISHER_WEBHOOK_URL")
        if (settings.REVENUE_LOOP_PUBLISHER_PROVIDER or "").strip().lower() == "stub":
            raise RuntimeError("Production cannot use REVENUE_LOOP_PUBLISHER_PROVIDER=stub")
        if settings.ALLOW_SIMULATION_PUBLISH:
            raise RuntimeError("Production requires ALLOW_SIMULATION_PUBLISH=false")

    providers_to_validate = ["openai"]
    async with AsyncSessionLocal() as session:
        errors = await validate_provider_requirements(session, providers_to_validate)
    if errors:
        detail = "; ".join(errors)
        if settings.is_production:
            raise RuntimeError(f"Missing required provider config: {detail}")
        logger.warning("startup_provider_config_incomplete", errors=errors)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log and optionally page on-call; return generic 500 JSON."""
    rid = request.headers.get("x-request-id") or request.headers.get("x-correlation-id") or ""
    logger = structlog.get_logger()
    logger.exception(
        "unhandled_exception",
        path=request.url.path,
        method=request.method,
        request_id=rid,
    )
    if settings.ALERTING_ENABLED:
        try:
            await notify_incident(
                title=f"Unhandled exception: {type(exc).__name__}",
                detail=str(exc)[:8000],
                severity="error",
                source="creator-ops-api",
                dedup_key=f"unhandled:{request.url.path}:{type(exc).__name__}",
                extra={"path": request.url.path, "method": request.method, "request_id": rid},
            )
        except Exception as alert_err:
            logger.warning("incident_notify_failed", error=str(alert_err))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
        headers={"X-Request-ID": rid} if rid else {},
    )


Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
).instrument(app).expose(app, include_in_schema=False, should_gzip=True)

app.include_router(health_router)
app.include_router(api_router, prefix="/api")
