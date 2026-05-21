"""Global application settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "Automatoria API"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: list[str] = [
        "https://api.automatoria.ru",
        "http://api.automatoria.ru",
        "https://automatoria.ru",
        "http://automatoria.ru",
        "https://chat.automatoria.ru",
        "http://chat.automatoria.ru",
        "http://localhost:3000",
        "http://localhost:5500",
        "http://localhost:8080",
        "http://127.0.0.1:5500",
        "http://127.0.0.1:8080",
    ]

    # ─── Redis (session cache) ───
    REDIS_URL: str = "redis://localhost:6379/0"
    SESSION_TTL_MINUTES: int = 90  # Redis cache TTL; PG is source of truth

    # ─── PostgreSQL (persistent storage) ───
    DATABASE_URL: str = "postgresql+asyncpg://automatoria:password@localhost:5432/automatoria"

    # ─── Periodic flush ───
    FLUSH_INTERVAL_SECONDS: int = 900  # 15 minutes

    # ─── Auth ───
    API_KEY: str = ""  # API key for bot-to-API authentication

    # ─── JWT ───
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_TTL_MINUTES: int = 15
    REFRESH_TOKEN_TTL_DAYS: int = 30

    # ─── Email (Resend) ───
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "Automatoria <noreply@automatoria.ru>"
    CHAT_BASE_URL: str = "https://chat.automatoria.ru"

    # ─── Media API / Files ───
    MEDIA_API_BASE_URL: str = "http://178.72.171.111:5052"
    MEDIA_API_TIMEOUT_SECONDS: int = 30

    # ─── OpenRouter (image description + media generation) ───
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_GEMINI_IMAGE_MODEL: str = "google/gemini-2.5-flash"
    OPENROUTER_TIMEOUT_SECONDS: int = 40
    OPENROUTER_SITE_URL: str = ""
    OPENROUTER_SITE_NAME: str = "Automatoria"
    OPENROUTER_VIDEO_MODEL: str = "wan/wan2.1-t2v-14b"
    OPENROUTER_VIDEO_MAX_WAIT_SECONDS: int = 180


    # ─── Cookie ───
    COOKIE_MAX_AGE: int = 1_814_400  # 3 weeks in seconds

    # ─── Yandex SpeechKit ───
    YANDEX_SPEECHKIT_API_KEY: str = ""

    # ─── Webhook / External API ───
    WEBHOOK_URL: str = "http://localhost:8003/api/v1/webhook/receive"
    WEBHOOK_ENABLED: bool = True
    WEBHOOK_SECRET: str = ""
    WEBHOOK_TIMEOUT_SECONDS: int = 10

    # ─── Sites git deploy server ───
    SITES_GIT_HOST: str = "178.72.171.111"

    # ─── Deploy API (versioning: rollback/forward) ───
    DEPLOY_API_URL: str = "http://178.72.171.111:5061"
    DEPLOY_API_KEY: str = ""
    DEPLOY_ROLLBACK_TIMEOUT_SECONDS: int = 310

    # ─── AutoAi / LangGraph (site generation) ───
    AUTOAI_URL: str = "http://localhost:8123"
    AUTOAI_ASSISTANT_ID: str = "gen_graph"
    AUTOAI_TIMEOUT_SECONDS: int = 60
    AUTOAI_API_KEY: str = ""
    AUTOAI_CALLBACK_BASE_URL: str = ""

    # ─── Payments / Tochka API ───
    PUBLIC_BASE_URL: str = "http://localhost:8003"
    TOCHKA_USE_MOCK: bool = False
    TOCHKA_SANDBOX: bool = True
    TOCHKA_SANDBOX_TOKEN: str = "sandbox.jwt.token"
    TOCHKA_SANDBOX_BASE_URL: str = "https://enter.tochka.com/sandbox/v2/acquiring/v1.0"
    TOCHKA_API_BASE_URL: str = "https://enter.tochka.com/uapi/acquiring/v1.0"
    TOCHKA_API_TOKEN: str = ""
    TOCHKA_DEFAULT_CUSTOMER_CODE: str = "automatoria-test"
    TOCHKA_TIMEOUT_SECONDS: int = 20

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
