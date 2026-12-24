import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(ROOT_DIR / 'twiggy_dev.db').as_posix()}",
    )
    DATA_DIR: str = os.getenv("DATA_DIR", str(ROOT_DIR / "data"))
    JWT_SECRET: str = "dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    BACKEND_CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    ORDER_STEP_SECONDS: int = 10


settings = Settings()
