"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Centralized settings for the AI-ADGMS backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "AI-ADGMS — University B.D.T. College of Engineering"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api"

    # PostgreSQL Database (or SQLite for local dev/testing via DATABASE_URL)
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "ai_adgms"
    DATABASE_URL: str | None = None

    # Security / JWT
    SECRET_KEY: str = "ubdtce-ai-adgms-dev-secret-key-change-in-production-32chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://localhost:3000",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ]
    )

    # Storage
    UPLOAD_DIR: str = str(BACKEND_ROOT / "uploads")
    GENERATED_DOCS_DIR: str = str(BACKEND_ROOT / "generated_documents")
    TEMP_DIR: str = str(BACKEND_ROOT / "temp")
    MASTER_TEMPLATE_PATH: str = str(
        PROJECT_ROOT / "reference_documents" / "UBDTCE_MCA_Course_File_Blank_Template.docx"
    )
    MAX_UPLOAD_SIZE_MB: int = 25
    ALLOWED_UPLOAD_EXTENSIONS: str = ".pdf,.docx,.doc,.xlsx,.xls,.csv,.png,.jpg,.jpeg,.json"

    # OCR & Document Conversion
    TESSERACT_CMD: str = "tesseract"
    LIBREOFFICE_CMD: str = "soffice"
    OCR_DPI: int = 300
    OCR_LANGUAGE: str = "eng"

    # Optional External AI
    AI_PROVIDER: str = "local"
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""

    # UBDTCE Institutional Defaults
    DEFAULT_COLLEGE_NAME: str = "University B.D.T. College of Engineering, Davangere-577004, Karnataka"
    DEFAULT_COLLEGE_SUBTITLE: str = "(A Constituent College of Visvesvaraya Technological University, Belagavi-590018)"
    DEFAULT_COLLEGE_CODE: str = "UBDTCE"
    DEFAULT_DEPARTMENT: str = "DEPARTMENT OF MASTER OF COMPUTER APPLICATIONS"

    # Optional default seed passwords (dev only)
    SEED_ADMIN_PASSWORD: str = "Admin@123"
    SEED_FACULTY_PASSWORD: str = "Faculty@123"
    SEED_HOD_PASSWORD: str = "Hod@123"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("["):
                import json

                return json.loads(value)
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value  # type: ignore[return-value]

    @property
    def sqlalchemy_database_uri(self) -> str:
        """Return configured DATABASE_URL or assemble from PostgreSQL fields."""
        if self.DATABASE_URL:
            # Resolve relative SQLite paths from the backend directory, rather
            # than the process working directory. This keeps the database
            # consistent when uvicorn is started from the repository root with
            # ``--app-dir backend``.
            url = make_url(self.DATABASE_URL)
            if url.drivername.startswith("sqlite") and url.database not in (None, ":memory:"):
                database_path = Path(url.database)
                if not database_path.is_absolute():
                    url = url.set(database=str((BACKEND_ROOT / database_path).resolve()))
            return url.render_as_string(hide_password=False)
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [ext.strip().lower() for ext in self.ALLOWED_UPLOAD_EXTENSIONS.split(",") if ext.strip()]

    def ensure_storage_directories(self) -> None:
        """Create upload, temp, and generated document directories if missing."""
        Path(self.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.GENERATED_DOCS_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.TEMP_DIR).mkdir(parents=True, exist_ok=True)
        (Path(self.UPLOAD_DIR) / "templates").mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()


settings = get_settings()
