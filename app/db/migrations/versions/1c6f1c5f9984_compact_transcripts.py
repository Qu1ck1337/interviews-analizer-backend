"""compact transcripts storage

Revision ID: 1c6f1c5f9984
Revises: b8a644022d5e
Create Date: 2024-05-18 00:00:00.000000
"""
from __future__ import annotations

import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql import column, table


# revision identifiers, used by Alembic.
revision = "1c6f1c5f9984"
down_revision = "b8a644022d5e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transcripts",
        sa.Column(
            "interview_id",
            sa.Uuid(),
            sa.ForeignKey("interviews.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "segments",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("interview_id"),
    )

    conn = op.get_bind()
    transcripts_table = table(
        "transcripts",
        column("interview_id", sa.Uuid()),
        column("segments", postgresql.JSONB(astext_type=sa.Text())),
        column("created_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "mistake_bundles",
        sa.Column(
            "interview_id",
            sa.Uuid(),
            sa.ForeignKey("interviews.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "items",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("interview_id"),
    )
    mistake_bundles_table = table(
        "mistake_bundles",
        column("interview_id", sa.Uuid()),
        column("items", postgresql.JSONB(astext_type=sa.Text())),
        column("created_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "qa_bundles",
        sa.Column(
            "interview_id",
            sa.Uuid(),
            sa.ForeignKey("interviews.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "items",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("interview_id"),
    )
    qa_bundles_table = table(
        "qa_bundles",
        column("interview_id", sa.Uuid()),
        column("items", postgresql.JSONB(astext_type=sa.Text())),
        column("created_at", sa.DateTime(timezone=True)),
    )

    result = conn.execute(
        sa.text(
            """
            SELECT interview_id,
                   jsonb_agg(
                       jsonb_build_object(
                           'id', id::text,
                           'start', t_start,
                           'end', t_end,
                           'speaker', speaker,
                           'text', text,
                           'confidence', confidence
                       )
                       ORDER BY t_start
                   ) AS segments
            FROM transcript_segments
            GROUP BY interview_id
            """
        )
    )
    for row in result.mappings():
        conn.execute(
            transcripts_table.insert().values(
                interview_id=row["interview_id"],
                segments=row["segments"] or [],
                created_at=sa.func.now(),
            )
        )

    mistake_rows = conn.execute(
        sa.text(
            """
            SELECT interview_id,
                   jsonb_agg(
                       jsonb_build_object(
                           'id', id::text,
                           'title', title,
                           'severity', (severity)::text,
                           'tags', coalesce(to_jsonb(tags), '[]'::jsonb),
                           'quote', quote,
                           'correction', correction,
                           'timecode', timecode
                       )
                       ORDER BY timecode
                   ) AS items
            FROM mistakes
            GROUP BY interview_id
            """
        )
    )
    for row in mistake_rows.mappings():
        conn.execute(
            mistake_bundles_table.insert().values(
                interview_id=row["interview_id"],
                items=row["items"] or [],
                created_at=sa.func.now(),
            )
        )

    qa_rows = conn.execute(
        sa.text(
            """
            SELECT interview_id,
                   jsonb_agg(
                       jsonb_build_object(
                           'id', id::text,
                           'question', question,
                           'candidate_answer', candidate_answer,
                           'right_answer', right_answer,
                           'value', value,
                           'topic', topic,
                           'timecode', timecode
                       )
                       ORDER BY timecode
                   ) AS items
            FROM qa_pairs
            GROUP BY interview_id
            """
        )
    )
    for row in qa_rows.mappings():
        conn.execute(
            qa_bundles_table.insert().values(
                interview_id=row["interview_id"],
                items=row["items"] or [],
                created_at=sa.func.now(),
            )
        )

    op.drop_table("mistakes")
    op.execute("DROP TYPE IF EXISTS mistake_severity")
    op.drop_table("qa_pairs")
    op.drop_table("transcript_segments")


def downgrade() -> None:
    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("interview_id", sa.Uuid(), nullable=False),
        sa.Column("t_start", sa.Float(), nullable=False),
        sa.Column("t_end", sa.Float(), nullable=False),
        sa.Column("speaker", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_transcript_segments_interview_id"),
        "transcript_segments",
        ["interview_id"],
        unique=False,
    )

    conn = op.get_bind()
    transcript_segments_table = table(
        "transcript_segments",
        column("id", sa.Uuid()),
        column("interview_id", sa.Uuid()),
        column("t_start", sa.Float()),
        column("t_end", sa.Float()),
        column("speaker", sa.String(length=16)),
        column("text", sa.Text()),
        column("confidence", sa.Float()),
        column("created_at", sa.DateTime(timezone=True)),
    )

    result = conn.execute(sa.text("SELECT interview_id, segments FROM transcripts"))
    namespace = uuid.UUID("94a0ae9d-7f15-4a31-b348-5fec5f9c2c40")
    for row in result.mappings():
        segments = row["segments"] or []
        for index, segment in enumerate(segments):
            start = float(segment.get("start") or 0.0)
            end = float(segment.get("end") or 0.0)
            speaker = segment.get("speaker") or "Unknown"
            text = segment.get("text") or ""
            confidence = segment.get("confidence")
            seg_id = segment.get("id")
            if not seg_id:
                basis = f"{row['interview_id']}:{index}:{start}:{end}:{text}"
                seg_id = str(uuid.uuid5(namespace, basis))
            conn.execute(
                transcript_segments_table.insert().values(
                    id=uuid.UUID(seg_id),
                    interview_id=row["interview_id"],
                    t_start=start,
                    t_end=end,
                    speaker=speaker,
                    text=text,
                    confidence=confidence,
                    created_at=sa.func.now(),
                )
            )

    op.execute("CREATE TYPE mistake_severity AS ENUM ('low','med','high')")
    mistake_enum = postgresql.ENUM("low", "med", "high", name="mistake_severity", create_type=False)
    op.create_table(
        "mistakes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("interview_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("severity", mistake_enum, nullable=False),
        sa.Column("tags", sa.ARRAY(sa.String(length=64)), nullable=True),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("correction", sa.Text(), nullable=False),
        sa.Column("timecode", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mistakes_interview_id"), "mistakes", ["interview_id"], unique=False)

    op.create_table(
        "qa_pairs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("interview_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("candidate_answer", sa.Text(), nullable=False),
        sa.Column("right_answer", sa.Text(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("topic", sa.String(length=128), nullable=True),
        sa.Column("timecode", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_qa_pairs_interview_id"), "qa_pairs", ["interview_id"], unique=False)

    mistakes_table = table(
        "mistakes",
        column("id", sa.Uuid()),
        column("interview_id", sa.Uuid()),
        column("title", sa.String(length=255)),
        column("severity", mistake_enum),
        column("tags", sa.ARRAY(sa.String(length=64))),
        column("quote", sa.Text()),
        column("correction", sa.Text()),
        column("timecode", sa.Float()),
        column("created_at", sa.DateTime(timezone=True)),
    )

    qa_pairs_table = table(
        "qa_pairs",
        column("id", sa.Uuid()),
        column("interview_id", sa.Uuid()),
        column("question", sa.Text()),
        column("candidate_answer", sa.Text()),
        column("right_answer", sa.Text()),
        column("value", sa.Float()),
        column("topic", sa.String(length=128)),
        column("timecode", sa.Float()),
        column("created_at", sa.DateTime(timezone=True)),
    )

    mistake_rows = conn.execute(sa.text("SELECT interview_id, items FROM mistake_bundles"))
    for row in mistake_rows.mappings():
        items = row["items"] or []
        for item in items:
            raw_id = item.get("id")
            try:
                mistake_id = uuid.UUID(str(raw_id)) if raw_id else uuid.uuid4()
            except (ValueError, TypeError):
                mistake_id = uuid.uuid4()
            tags = item.get("tags") or []
            if isinstance(tags, list):
                tags_value = [str(tag) for tag in tags]
            else:
                tags_value = []
            severity_raw = str(item.get("severity") or "med").lower()
            if severity_raw not in {"low", "med", "high"}:
                severity_raw = "med"
            conn.execute(
                mistakes_table.insert().values(
                    id=mistake_id,
                    interview_id=row["interview_id"],
                    title=str(item.get("title") or ""),
                    severity=severity_raw,
                    tags=tags_value,
                    quote=str(item.get("quote") or ""),
                    correction=str(item.get("correction") or ""),
                    timecode=float(item.get("timecode") or 0.0),
                    created_at=sa.func.now(),
                )
            )

    qa_rows = conn.execute(sa.text("SELECT interview_id, items FROM qa_bundles"))
    for row in qa_rows.mappings():
        items = row["items"] or []
        for item in items:
            raw_id = item.get("id")
            try:
                qa_id = uuid.UUID(str(raw_id)) if raw_id else uuid.uuid4()
            except (ValueError, TypeError):
                qa_id = uuid.uuid4()
            conn.execute(
                qa_pairs_table.insert().values(
                    id=qa_id,
                    interview_id=row["interview_id"],
                    question=str(item.get("question") or ""),
                    candidate_answer=str(item.get("candidate_answer") or ""),
                    right_answer=str(item.get("right_answer") or ""),
                    value=float(item.get("value") or 0.0),
                    topic=item.get("topic"),
                    timecode=float(item.get("timecode") or 0.0),
                    created_at=sa.func.now(),
                )
            )

    op.drop_table("mistake_bundles")
    op.drop_table("qa_bundles")
    op.drop_table("transcripts")
