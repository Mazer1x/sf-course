"""SQLAlchemy models for persistent survey storage.

Shared schema between API and Telegram bot.
All tables are created via db/init.sql (or auto-created by init_db).
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


class UserRecord(Base):
    """Registered user (Telegram or web)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int | None] = mapped_column(
        BigInteger, unique=True, nullable=True
    )
    source: Mapped[str] = mapped_column(String(16), default="telegram")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    # Web auth fields
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    reset_token_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reset_token_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sessions: Mapped[list["SurveySessionRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class SurveySessionRecord(Base):
    """One survey attempt — the central entity."""

    __tablename__ = "survey_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(16), default="web")
    telegram_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="in_progress")
    current_stage: Mapped[str] = mapped_column(String(16), default="strategy")
    current_state: Mapped[str] = mapped_column(String(64), default="welcome")
    selected_variant: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True
    )
    return_to_summary: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    flushed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[UserRecord | None] = relationship(back_populates="sessions")
    answers: Mapped[list["AnswerRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    generated_sites: Mapped[list["GeneratedSiteRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    domains: Mapped[list["DomainRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    payments: Mapped[list["PaymentRecord"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class AnswerRecord(Base):
    """One answer to one question — normalized for analytics."""

    __tablename__ = "answers"
    __table_args__ = (
        UniqueConstraint("session_id", "question_key", name="uq_answer_per_question"),
        Index("idx_answers_key", "question_key"),
        Index("idx_answers_stage", "stage"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("survey_sessions.id", ondelete="CASCADE"), index=True
    )
    stage: Mapped[str] = mapped_column(String(16), default="other")
    question_key: Mapped[str] = mapped_column(String(64))
    answer_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_type: Mapped[str] = mapped_column(String(16), default="text")
    is_skipped: Mapped[bool] = mapped_column(Boolean, default=False)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    session: Mapped[SurveySessionRecord] = relationship(back_populates="answers")


class GeneratedSiteRecord(Base):
    """A generated site variant (1 of 3)."""

    __tablename__ = "generated_sites"
    __table_args__ = (
        UniqueConstraint("session_id", "variant_number", name="uq_site_variant"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("survey_sessions.id", ondelete="CASCADE"), index=True
    )
    variant_number: Mapped[int] = mapped_column(SmallInteger)
    preview_hash: Mapped[str] = mapped_column(String(32), unique=True)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False)
    generator_input: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    generator_response: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    session: Mapped[SurveySessionRecord] = relationship(
        back_populates="generated_sites"
    )
    edit_requests: Mapped[list["EditRequestRecord"]] = relationship(
        back_populates="site", cascade="all, delete-orphan"
    )
    domains: Mapped[list["DomainRecord"]] = relationship(
        back_populates="site"
    )


class DomainRecord(Base):
    """Domain lifecycle: suggested → selected → registered → active."""

    __tablename__ = "domains"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("survey_sessions.id", ondelete="CASCADE"), index=True
    )
    site_id: Mapped[int | None] = mapped_column(
        ForeignKey("generated_sites.id", ondelete="SET NULL"), nullable=True
    )
    domain_name: Mapped[str] = mapped_column(String(255))
    domain_type: Mapped[str] = mapped_column(String(16), default="preview")
    status: Mapped[str] = mapped_column(String(16), default="suggested")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    session: Mapped[SurveySessionRecord] = relationship(back_populates="domains")
    site: Mapped[GeneratedSiteRecord | None] = relationship(
        back_populates="domains"
    )


class EditRequestRecord(Base):
    """Edit iteration on a selected site variant."""

    __tablename__ = "edit_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    site_id: Mapped[int] = mapped_column(
        ForeignKey("generated_sites.id", ondelete="CASCADE"), index=True
    )
    iteration: Mapped[int] = mapped_column(SmallInteger)
    edit_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    description: Mapped[str] = mapped_column(Text)
    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    site: Mapped[GeneratedSiteRecord] = relationship(
        back_populates="edit_requests"
    )


class PaymentRecord(Base):
    """Payment for a session."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("survey_sessions.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[float] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="RUB")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    method: Mapped[str | None] = mapped_column(String(16), nullable=True)
    promo_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    session: Mapped[SurveySessionRecord] = relationship(back_populates="payments")
