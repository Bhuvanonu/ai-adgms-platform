"""FastAPI application entrypoint for AI-ADGMS (UBDTCE Edition)."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import api_router
from app.core.config import settings
from app.core.database import Base, SessionLocal, check_database_connection, engine
from app.core.seed import seed_initial_data
import app.models  # noqa: F401 - register all ORM models
from app.services.docx_template_engine import extract_template_logos


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure storage dirs, schema (when using SQLite dev mode), and seed defaults exist."""
    settings.ensure_storage_directories()
    if settings.sqlalchemy_database_uri.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    try:
        with SessionLocal() as db:
            seed_initial_data(db)
    except Exception:
        # In production before migrations run, skip gracefully
        pass
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-Powered Academic Document Generation & Management System (AI-ADGMS) "
        "for University B.D.T. College of Engineering, Davangere."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-PDF-Engine", "Content-Disposition"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/api/branding/logo/{side}", tags=["System"])
def get_ubdtce_logo(side: str):
    """Serve the original untouched UBDTCE/VTU logo PNG extracted from the master DOCX."""
    if side not in {"left", "right"}:
        raise HTTPException(status_code=400, detail="side must be 'left' or 'right'")
    logos = extract_template_logos()
    if side not in logos:
        raise HTTPException(status_code=404, detail="Logo not found in master template")
    return Response(content=logos[side], media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/health", tags=["System"])
def health_check():
    """Service and database healthcheck endpoint."""
    try:
        check_database_connection()
        return {
            "status": "healthy",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
            "database": "connected",
        }
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "degraded",
                "service": settings.APP_NAME,
                "version": settings.APP_VERSION,
                "database": f"unavailable: {exc.__class__.__name__}",
            },
        )


@app.get("/", tags=["System"])
def root_status():
    """Provide a clear response when the backend base URL is opened directly."""
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "api_docs": "/docs",
        "health": "/api/health",
    }
