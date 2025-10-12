from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.schemas.interview import InterviewStatus


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lang: Mapped[str] = mapped_column(String(16), default="auto")
    status: Mapped[InterviewStatus] = mapped_column(Enum(InterviewStatus, name="interview_status"), default=InterviewStatus.processing)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    vad: Mapped[bool] = mapped_column(default=True)
    priority: Mapped[str] = mapped_column(String(16), default="standard")
    meta: Mapped[dict | None] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    user: Mapped["User"] = relationship(back_populates="interviews")
    jobs: Mapped[list["Job"]] = relationship(back_populates="interview", cascade="all, delete-orphan")
    transcript_segments: Mapped[list["TranscriptSegment"]] = relationship(back_populates="interview", cascade="all, delete-orphan")
    qa_pairs: Mapped[list["QAPair"]] = relationship(back_populates="interview", cascade="all, delete-orphan")
    mistakes: Mapped[list["Mistake"]] = relationship(back_populates="interview", cascade="all, delete-orphan")
    summary: Mapped["Summary | None"] = relationship(back_populates="interview", cascade="all, delete-orphan", uselist=False)
    reports: Mapped[list["Report"]] = relationship(back_populates="interview", cascade="all, delete-orphan")
    model_runs: Mapped[list["ModelRun"]] = relationship(back_populates="interview", cascade="all, delete-orphan")


from app.db.models.job import Job  # noqa: E402
from app.db.models.user import User  # noqa: E402
from app.db.models.transcript import TranscriptSegment  # noqa: E402
from app.db.models.qa import QAPair  # noqa: E402
from app.db.models.analysis import Mistake, Summary  # noqa: E402
from app.db.models.report import Report  # noqa: E402
from app.db.models.model_run import ModelRun  # noqa: E402

__all__ = ["Interview"]
