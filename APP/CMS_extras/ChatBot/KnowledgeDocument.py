from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from APP.Utils.Database.DatabaseConfig import Base


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_document"

    documentId: Mapped[int] = mapped_column("document_id", Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column("title", String(200), nullable=False)
    sourceType: Mapped[str] = mapped_column("source_type", String(30), nullable=False)
    scopeType: Mapped[str] = mapped_column("scope_type", String(30), nullable=False)
    scopeRef: Mapped[str | None] = mapped_column("scope_ref", String(100), nullable=True)
    storagePath: Mapped[str | None] = mapped_column("storage_path", String(255), nullable=True)
    ingestionStatus: Mapped[str] = mapped_column("ingestion_status", String(30), nullable=False, default="pending")
    createdAt: Mapped[datetime | None] = mapped_column("created_at", DateTime(timezone=True), server_default=func.now())
    summary: Mapped[str | None] = mapped_column("summary", Text, nullable=True)
