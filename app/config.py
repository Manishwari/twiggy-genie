from dotenv import load_dotenv
load_dotenv()
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite+aiosqlite:///./twiggy.db"
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(120, ge=5, le=1440)
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GENIE_MODE: str = "hybrid"
    TWIGGY_API_URL: str = "http://127.0.0.1:8001"
    MCP_SERVER_URL: str = "http://127.0.0.1:8001/mcp"
    PUBLIC_HOST: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
if settings.SECRET_KEY == "REPLACE_WITH_RANDOM_SECRET":
    raise RuntimeError("Run python scripts/setup_env.py to generate a secret.")
if settings.DATABASE_URL.startswith("postgresql://"):
    settings.DATABASE_URL = settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
if settings.DATABASE_URL.startswith("postgres://"):
    settings.DATABASE_URL = settings.DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
