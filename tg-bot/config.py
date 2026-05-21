from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    BOT_TOKEN: str = ""
    TELEGRAM_BOT_TOKEN: str = ""
    REDIS_URL: str = "redis://localhost:6379/0"
    SURVEY_API_BASE: str = "https://api.automatoria.ru/api/v1/survey"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "openai/gpt-4o-mini"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def effective_bot_token(self) -> str:
        return self.BOT_TOKEN or self.TELEGRAM_BOT_TOKEN


settings = Settings()
