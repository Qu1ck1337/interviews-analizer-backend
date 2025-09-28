from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class IssueSeverity(str, Enum):
    low = "low"
    med = "med"
    high = "high"


class AnalysisIssue(Base):
    __tablename__ = "analysis_issues"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    interview_id: Mapped[UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    qa_id: Mapped[UUID | None] = mapped_column(ForeignKey("qa_pairs.id", ondelete="SET NULL"), nullable=True)
    severity: Mapped[IssueSeverity] = mapped_column(SAEnum(IssueSeverity, name="issue_severity"), default=IssueSeverity.med)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    correction: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    interview: Mapped["Interview"] = relationship(back_populates="issues")
    qa_pair: Mapped[QAPair | None] = relationship(back_populates="analysis_issues")


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    interview_id: Mapped[UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    dimension: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    rubric_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    interview: Mapped["Interview"] = relationship(back_populates="scores")


from app.db.models.interview import Interview  # noqa: E402
from app.db.models.qa import QAPair  # noqa: E402

QAPair.analysis_issues = relationship(
    "AnalysisIssue",
    back_populates="qa_pair",
    cascade="all, delete-orphan",
)

__all__ = ["AnalysisIssue", "Score", "IssueSeverity"]
