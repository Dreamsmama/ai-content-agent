from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import List, Literal


class Settings(BaseSettings):
    # App
    APP_NAME: str = "AI Content Agent"
    APP_VERSION: str = "0.2.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_content_agent"

    # LLM — switch provider via env var
    LLM_PROVIDER: Literal["openai", "anthropic", "qwen", "mock"] = "mock"
    LLM_MODEL: str = "gpt-4o"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""   # 自定义 base_url（火山方舟等兼容接口必填）

    # Whisper
    WHISPER_ENABLED: bool = False
    WHISPER_MODEL: str = "base"  # tiny / base / small / medium / large

    # Seedream 封面图（火山方舟，可与 LLM 共用 API Key）
    SEEDREAM_ENABLED: bool = True
    SEEDREAM_MODEL: str = "doubao-seedream-4-5-251128"
    SEEDREAM_API_KEY: str = ""  # 空则复用 LLM_API_KEY

    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # File uploads
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 500

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
