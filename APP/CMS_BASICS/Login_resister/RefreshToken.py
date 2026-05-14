from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    refreshTokenId: Mapped[int] = mapped_column("refresh_token_id", Integer, primary_key=True, autoincrement=True)
    userId: Mapped[int] = mapped_column("user_id", ForeignKey("users.user_id"), nullable=False, index=True)
    tokenHash: Mapped[str] = mapped_column("token_hash", String(128), nullable=False, unique=True)
    userAgent: Mapped[str | None] = mapped_column("user_agent", String(255), nullable=True)
    ipAddress: Mapped[str | None] = mapped_column("ip_address", String(64), nullable=True)
    issuedAt: Mapped[datetime | None] = mapped_column("issued_at", DateTime(timezone=True), server_default=func.now())
    expiresAt: Mapped[datetime] = mapped_column("expires_at", DateTime(timezone=True), nullable=False, index=True)
    revokedAt: Mapped[datetime | None] = mapped_column("revoked_at", DateTime(timezone=True), nullable=True, index=True)

    user = relationship("User")
