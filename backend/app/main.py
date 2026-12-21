"""
AgriSathi – Smart Agriculture Support System
Main FastAPI application entry point.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.database import Base, SessionLocal, engine
from app.db.seed import seed_database
from app.routers import (
    assistant,
    auth,
    crop_recommend,
    crops,
    dashboard,
    disease,
    fertilizers,
    schemes,
    weather,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite tables and seed reference data on startup."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Original REST API for AgriSathi – Smart Agriculture Support System. "
        "Provides secure farmer authentication, ML crop recommendation, crop & fertilizer "
        "reference libraries, live weather, plant disease detection, AI farming assistance, "
        "and government agricultural schemes."
    ),
    lifespan=lifespan,
)

# Configure CORS for the separate frontend server
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    """Return cleaner validation messages suitable for displaying in frontend forms."""
    errors = []
    for err in exc.errors():
        loc = [str(part) for part in err.get("loc", []) if part not in ("body",)]
        field = ".".join(loc) or "input"
        msg = err.get("msg", "Invalid value")
        errors.append(f"{field}: {msg}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": "; ".join(errors), "errors": errors},
    )


@app.get("/", tags=["Health"])
def root() -> dict:
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["Health"])
def health_check() -> dict:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


# Register all 9 AgriSathi module routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(crop_recommend.router)
app.include_router(crops.router)
app.include_router(fertilizers.router)
app.include_router(weather.router)
app.include_router(disease.router)
app.include_router(assistant.router)
app.include_router(schemes.router)
