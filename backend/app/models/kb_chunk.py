"""知识库分块模型"""

import uuid
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, func, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class KBChunk(Base):
    __tablename__ = "kb_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("kb_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    vector_id: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")  # JSON: {page_number, headings, ...}
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # 关系
    document: Mapped["KBDocument"] = relationship("KBDocument", back_populates="chunks")

    def __repr__(self) -> str:
        return f"<KBChunk {self.chunk_index} of {self.document_id}>"
