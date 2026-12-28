"""Environment-based application configuration."""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Load runtime settings from environment variables and an optional .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "TechForce Recruiting API"
    app_env: str = "development"
    app_debug: bool = False

    database_url: str = Field(
        ...,
        description="SQLAlchemy database URL. Must use a PostgreSQL driver.",
    )
    test_database_url: str | None = None

    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_echo: bool = False

    cors_origins: str = "http://localhost:5173"
    init_db_on_startup: bool = False
    max_upload_bytes: int = 1_048_576
    recruiters_csv_path: str = "../recruiters.csv"
    import_admin_credential: str = Field(
        ...,
        min_length=1,
        description="Shared secret required by POST /api/v1/candidates/import.",
    )

    @field_validator("database_url", "test_database_url")
    @classmethod
    def validate_postgres_url(cls, value: str | None) -> str | None:
        """Reject non-PostgreSQL URLs so the app cannot silently fall back to SQLite."""
        if value is None or value == "":
            return None
        if not value.startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL SQLAlchemy URL")
        return value

    @field_validator("import_admin_credential")
    @classmethod
    def validate_import_admin_credential(cls, value: str) -> str:
        """Reject a blank import-admin credential so the write endpoint cannot start open."""
        if value.strip() == "":
            raise ValueError("IMPORT_ADMIN_CREDENTIAL must be configured")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """Return CORS origins as a list parsed from the comma-separated setting."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return the active database URL, preferring the test URL in the test environment."""
        if self.app_env == "test" and self.test_database_url:
            return self.test_database_url
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance for dependency injection."""
    return Settings()
