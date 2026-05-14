from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class ChatMessage(Base):
    __tablename__ = "chat_message"

    chatMessageId: Mapped[int] = mapped_column("chat_message_id", Integer, primary_key=True, autoincrement=True)
    chatSessionId: Mapped[int] = mapped_column("chat_session_id", ForeignKey("chat_session.chat_session_id"), nullable=False)
    senderType: Mapped[str] = mapped_column("sender_type", String(20), nullable=False)
    senderUserId: Mapped[int | None] = mapped_column("sender_user_id", ForeignKey("users.user_id"), nullable=True)
    messageText: Mapped[str] = mapped_column("message_text", Text, nullable=False)
    messageMetadataJson: Mapped[dict | None] = mapped_column("message_metadata_json", JSON, nullable=True)
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())

    chatSession = relationship("ChatSession")
    senderUser = relationship("User")
