"""Database connections: Redis (cache) + PostgreSQL (persistent storage).

Redis is the session cache with 90-min TTL.
PostgreSQL is the source of truth (via periodic flush).
"""

import logging

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from src.config import settings

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════
# SQLAlchemy (PostgreSQL)
# ═══════════════════════════════════════


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=5,
    max_overflow=2,
)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    """Dependency: yields an async SQLAlchemy session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Each entry is a single idempotent SQL statement (asyncpg requires one at a time)
_MIGRATION_STATEMENTS = [
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT UNIQUE",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash TEXT",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN DEFAULT FALSE",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_hash TEXT",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS reset_token_expires TIMESTAMPTZ",
    "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
]


async def init_db() -> None:
    """Create all tables on startup, then apply incremental migrations."""
    from src.survey.models import (  # noqa: F401
        AnswerRecord,
        DomainRecord,
        EditRequestRecord,
        GeneratedSiteRecord,
        PaymentRecord,
        SurveySessionRecord,
        UserRecord,
    )

    from sqlalchemy import text

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for stmt in _MIGRATION_STATEMENTS:
            await conn.execute(text(stmt))
    logger.info("PostgreSQL tables ready")


async def close_db() -> None:
    """Dispose engine on shutdown."""
    await engine.dispose()
    logger.info("PostgreSQL engine disposed")


# ═══════════════════════════════════════
# Redis (session cache)
# ═══════════════════════════════════════

_redis: aioredis.Redis | None = None


async def init_redis() -> None:
    """Connect to Redis on startup."""
    global _redis
    _redis = aioredis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )
    await _redis.ping()
    logger.info("Redis connected")


async def close_redis() -> None:
    """Disconnect Redis on shutdown."""
    global _redis
    if _redis:
        await _redis.aclose()
        _redis = None
        logger.info("Redis disconnected")


def get_redis() -> aioredis.Redis:
    """Get the Redis client. Raises if not initialized."""
    if _redis is None:
        raise RuntimeError("Redis not initialized. Call init_redis() first.")
    return _redis
