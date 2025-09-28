from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class QAPair(Base):
    __tablename__ = "qa_pairs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    interview_id: Mapped[UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    question_seg_id: Mapped[UUID] = mapped_column(ForeignKey("transcript_segments.id", ondelete="SET NULL"), nullable=True)
    answer_seg_ids: Mapped[list[UUID]] = mapped_column(ARRAY(PGUUID(as_uuid=True)), nullable=False, default=list)
    topic: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    interview: Mapped["Interview"] = relationship(back_populates="qa_pairs")
    question_segment: Mapped["TranscriptSegment"] = relationship(foreign_keys=[question_seg_id])


from app.db.models.interview import Interview  # noqa: E402
from app.db.models.transcript import TranscriptSegment  # noqa: E402

__all__ = ["QAPair"]
