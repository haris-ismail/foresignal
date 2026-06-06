import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pythonjsonlogger import jsonlogger
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
import redis.asyncio as aioredis
from sqlalchemy import text

from app.api.v1.router import v1_router
from app.core.config import settings
from app.core.database import async_session_factory
from app.core.exceptions import add_exception_handlers
from app.core.middleware import RequestIDMiddleware, RequestLoggingMiddleware
from app.integrations.langsmith_client import configure_environment as configure_langsmith

# ---------------------------------------------------------------------------
# Structured JSON logging
# ---------------------------------------------------------------------------
log_handler = logging.StreamHandler(sys.stdout)
formatter = jsonlogger.JsonFormatter(
    fmt="%(asctime)s %(name)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log_handler.setFormatter(formatter)

root_logger = logging.getLogger()
root_logger.handlers.clear()
root_logger.addHandler(log_handler)
root_logger.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Rate limiter (slowapi)
# ---------------------------------------------------------------------------


def _key_func(request: Request) -> str:
    """Use authenticated user id when available, otherwise fall back to IP."""
    user = getattr(request.state, "user", None)
    if user and hasattr(user, "id"):
        return f"user:{user.id}"
    return get_remote_address(request)


limiter = Limiter(key_func=_key_func, default_limits=["100/minute", "1000/hour"])

# ---------------------------------------------------------------------------
# Redis client (shared, lazy-init)
# ---------------------------------------------------------------------------
_redis_client: aioredis.Redis | None = None


async def _get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Foresignal API starting up", extra={"env": settings.APP_ENV})
    configure_langsmith()
    yield
    logger.info("Foresignal API shutting down")
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Foresignal API",
    description="Intent-signal detection and sales intelligence platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.ENABLE_API_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
)

# -- Middleware (order matters: outermost first) ----------------------------
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -- Rate limiting ----------------------------------------------------------
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# -- Exception handlers -----------------------------------------------------
add_exception_handlers(app)

# -- Routers ----------------------------------------------------------------
app.include_router(v1_router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Health"])
async def health_check() -> JSONResponse:
    """Deep health check: verifies database and Redis connectivity."""
    db_status = "ok"
    redis_status = "ok"
    overall = "ok"

    # Check database
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Health check: DB unreachable", extra={"error": str(exc)})
        db_status = "error"
        overall = "degraded"

    # Check Redis
    try:
        r = await _get_redis()
        await r.ping()
    except Exception as exc:
        logger.error("Health check: Redis unreachable", extra={"error": str(exc)})
        redis_status = "error"
        overall = "degraded"

    status_code = 200 if overall == "ok" else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": overall,
            "db": db_status,
            "redis": redis_status,
            "version": "1.0.0",
        },
    )
