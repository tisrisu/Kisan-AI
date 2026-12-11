"""
KisanAI - FastAPI application entry point
"""

import asyncio
import hmac
import logging
import sys
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# The backend imports the ml package from the repo root.
project_root = str(Path(__file__).resolve().parent.parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.config import settings
from app.db.database import init_db
from app.db.seed import seed_knowledge_base
from app.services.ml_service import ModelUnavailable, get_ml_service
from app.services.retention import run_daily
from app.api.routes import auth, diagnosis, feedback, history

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.APP_NAME} {settings.APP_VERSION}")
    await init_db()
    await seed_knowledge_base()

    # Load the model once. Without it the API still serves reference data,
    # and /diagnose answers 503.
    try:
        get_ml_service().get_engine()
    except ModelUnavailable as e:
        logger.warning(f"Diagnosis disabled: {e}")

    cleanup = asyncio.create_task(run_daily()) if settings.RETENTION_DAYS > 0 else None
    yield
    if cleanup:
        cleanup.cancel()
        # Let a pass that is mid-query finish unwinding before the database closes.
        await asyncio.gather(cleanup, return_exceptions=True)
    logger.info(f"Shutting down {settings.APP_NAME}")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered crop disease diagnosis for Indian farmers. "
                "Multi-modal fusion (Image + Text + Context) with per-district fine-tuning.",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

@app.middleware("http")
async def refuse_large_bodies(request: Request, call_next):
    """Turn away oversized uploads before they are read into a temp file."""
    size = request.headers.get("content-length")
    if size and size.isdigit() and int(size) > settings.MAX_REQUEST_SIZE:
        return JSONResponse(status_code=413, content={"detail": "Upload too large. Maximum size is 10MB."})
    return await call_next(request)


@app.middleware("http")
async def demo_lock(request: Request, call_next):
    """With DEMO_PASSWORD set, API calls need it in the X-Demo-Key header."""
    if (settings.DEMO_PASSWORD and request.url.path.startswith(settings.API_PREFIX)
            and not hmac.compare_digest(request.headers.get("x-demo-key", ""), settings.DEMO_PASSWORD)):
        return JSONResponse(status_code=401, content={"detail": "demo_locked"})
    return await call_next(request)


# CORS (added last, so it also wraps the error answers above)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(diagnosis.router, prefix=settings.API_PREFIX, tags=["Diagnosis"])
app.include_router(feedback.router, prefix=settings.API_PREFIX, tags=["Feedback"])
app.include_router(history.router, prefix=settings.API_PREFIX, tags=["History & Data"])
app.include_router(auth.router, prefix=settings.API_PREFIX, tags=["Accounts"])


@app.get(f"{settings.API_PREFIX}/demo-check")
async def demo_check():
    """Answers 200 once the demo password is right (or when none is set)."""
    return {"ok": True}


@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "AI-powered crop disease diagnosis for Indian farmers",
        "docs": "/docs",
        "api_prefix": settings.API_PREFIX,
    }
