from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MistakeSeverity(str, Enum):
    low = "low"
    med = "med"
    high = "high"


class Mistake(Base):
    __tablename__ = "mistakes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    interview_id: Mapped[UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[MistakeSeverity] = mapped_column(SAEnum(MistakeSeverity, name="mistake_severity"), default=MistakeSeverity.med)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(64)), default=list)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    correction: Mapped[str] = mapped_column(Text, nullable=False)
    timecode: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    interview: Mapped["Interview"] = relationship(back_populates="mistakes")


class Summary(Base):
    __tablename__ = "summaries"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    interview_id: Mapped[UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), unique=True)
    strengths: Mapped[list[str]] = mapped_column(JSONB, default=list)
    gaps: Mapped[list[str]] = mapped_column(JSONB, default=list)
    dev_plan: Mapped[list[str]] = mapped_column(JSONB, default=list)
    qa_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    weak_qas: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    critical_mistakes: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    interview: Mapped["Interview"] = relationship(back_populates="summary")


from app.db.models.interview import Interview  # noqa: E402

__all__ = ["Mistake", "Summary", "MistakeSeverity"]
