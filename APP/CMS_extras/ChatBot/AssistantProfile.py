from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class AssistantProfile(Base):
    __tablename__ = "assistant_profile"

    assistantId: Mapped[int] = mapped_column("assistant_id", Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column("name", String(100), nullable=False)
    scopeType: Mapped[str] = mapped_column("scope_type", String(30), nullable=False)
    scopeRef: Mapped[str | None] = mapped_column("scope_ref", String(100), nullable=True)
    systemPrompt: Mapped[str | None] = mapped_column("system_prompt", Text, nullable=True)
    isActive: Mapped[bool] = mapped_column("is_active", Boolean, nullable=False, default=True)
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())
