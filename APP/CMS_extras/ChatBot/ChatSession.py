from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class ChatSession(Base):
    __tablename__ = "chat_session"

    chatSessionId: Mapped[int] = mapped_column("chat_session_id", Integer, primary_key=True, autoincrement=True)
    assistantId: Mapped[int | None] = mapped_column("assistant_id", ForeignKey("assistant_profile.assistant_id"), nullable=True)
    userId: Mapped[int] = mapped_column("user_id", ForeignKey("users.user_id"), nullable=False)
    contextType: Mapped[str] = mapped_column("context_type", String(30), nullable=False)
    contextRef: Mapped[str | None] = mapped_column("context_ref", String(100), nullable=True)
    startedAt: Mapped[datetime | None] = mapped_column("started_at", DateTime(timezone=True), server_default=func.now())
    endedAt: Mapped[datetime | None] = mapped_column("ended_at", DateTime(timezone=True), nullable=True)

    assistant = relationship("AssistantProfile")
    user = relationship("User")
