from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MistakeSeverity(str, Enum):
    low = "low"
    med = "med"
    high = "high"


class MistakeBundle(Base):
    __tablename__ = "mistake_bundles"

    interview_id: Mapped[UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"),
        primary_key=True,
    )
    items: Mapped[list[dict]] = mapped_column(JSONB, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    interview: Mapped["Interview"] = relationship(back_populates="mistake_bundle")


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

__all__ = ["MistakeBundle", "Summary", "MistakeSeverity"]
