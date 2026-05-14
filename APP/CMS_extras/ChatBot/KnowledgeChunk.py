from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from APP.Utils.Database.DatabaseConfig import Base


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunk"

    chunkId: Mapped[int] = mapped_column("chunk_id", Integer, primary_key=True, autoincrement=True)
    documentId: Mapped[int] = mapped_column("document_id", ForeignKey("knowledge_document.document_id"), nullable=False)
    chunkText: Mapped[str] = mapped_column("chunk_text", Text, nullable=False)
    embeddingKey: Mapped[str | None] = mapped_column("embedding_key", String(255), nullable=True)
    vectorRef: Mapped[str | None] = mapped_column("vector_ref", String(255), nullable=True)
    chunkOrder: Mapped[int] = mapped_column("chunk_order", Integer, nullable=False)

    document = relationship("KnowledgeDocument")
