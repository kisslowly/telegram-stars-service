"""
Центральная конфигурация приложения.
Все настройки берутся из переменных окружения (.env в разработке,
Docker/K8s secrets в продакшене).
"""
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Общие ---
    ENV: str = Field(default="development")
    DEBUG: bool = Field(default=False)
    PROJECT_NAME: str = Field(default="telegram-stars-service")

    # --- API ---
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: List[str] = ["*"]

    # --- Безопасность / JWT ---
    JWT_SECRET_KEY: str = Field(default="CHANGE_ME_IN_PROD")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 30

    # --- База данных ---
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "stars_user"
    POSTGRES_PASSWORD: str = "stars_password"
    POSTGRES_DB: str = "stars_db"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def SYNC_DATABASE_URL(self) -> str:
        # используется Alembic (синхронный движок для миграций)
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # --- Redis ---
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None

    @property
    def REDIS_URL(self) -> str:
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # --- Celery ---
    CELERY_BROKER_DB: int = 1
    CELERY_BACKEND_DB: int = 2

    @property
    def CELERY_BROKER_URL(self) -> str:
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.CELERY_BROKER_DB}"

    @property
    def CELERY_RESULT_BACKEND(self) -> str:
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.CELERY_BACKEND_DB}"

    # --- Telegram ---
    TELEGRAM_BOT_TOKEN: str = Field(default="000000:CHANGE_ME")
    TELEGRAM_WEBHOOK_SECRET: str = Field(default="CHANGE_ME_WEBHOOK_SECRET")
    TELEGRAM_WEBHOOK_PATH: str = "/telegram/webhook"
    TELEGRAM_WEBHOOK_URL: str = Field(default="https://example.com/telegram/webhook")
    # Провайдер-токен для Telegram Payments (пустая строка означает
    # оплату нативными Stars через currency=XTR, provider_token не требуется)
    TELEGRAM_PAYMENTS_PROVIDER_TOKEN: str = Field(default="")
    TELEGRAM_STARS_CURRENCY: str = "XTR"

    # --- Идемпотентность / блокировки ---
    IDEMPOTENCY_LOCK_TTL_SECONDS: int = 30
    ORDER_EXPIRATION_MINUTES: int = 15

    # --- Логирование ---
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True

    # --- Rate limit ---
    RATE_LIMIT_PER_MINUTE: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
