from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, String, Text, func, true
from sqlalchemy.orm import DeclarativeBase, Mapped, MappedAsDataclass, mapped_column, relationship


class Base(MappedAsDataclass, DeclarativeBase):
    pass


class TelegramAccount(Base):
    """A connected Telegram account."""

    __tablename__ = "telegram_accounts"

    id: Mapped[int] = mapped_column(primary_key=True, init=False)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    display_name: Mapped[str]
    first_name: Mapped[str | None] = mapped_column(default=None)
    last_name: Mapped[str | None] = mapped_column(default=None)
    username: Mapped[str | None] = mapped_column(default=None)
    phone: Mapped[str | None] = mapped_column(default=None, repr=False)
    premium: Mapped[bool] = mapped_column(default=False)
    mcp_enabled: Mapped[bool] = mapped_column(default=True, server_default=true())
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default_factory=dict, repr=False)
    created_id: Mapped[str] = mapped_column(String(21), kw_only=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), init=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        init=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
    sessions: Mapped[list["TelegramSession"]] = relationship(
        init=False, repr=False, cascade="all, delete-orphan"
    )


class SessionStatus(StrEnum):
    ACTIVE = "active"
    DISCONNECTED = "disconnected"
    REVOKED = "revoked"


class TelegramSession(Base):
    """An authorized session for a connected account."""

    __tablename__ = "telegram_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, init=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("telegram_accounts.id"), index=True)
    session: Mapped[str] = mapped_column(Text, repr=False)
    status: Mapped[str] = mapped_column(
        String(16), default=SessionStatus.ACTIVE, server_default=SessionStatus.ACTIVE
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), init=False, server_default=func.current_timestamp()
    )
