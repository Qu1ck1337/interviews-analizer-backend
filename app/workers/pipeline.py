from __future__ import annotations

import json
import logging
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Sequence
from uuid import UUID, uuid5

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db import models
from app.db.models.analysis import MistakeSeverity
from app.integrations.s3 import S3StorageClient
from app.schemas.interview import InterviewStatus
from app.schemas.job import JobState
from app.workers.services.config_loader import load_config
from app.workers.services.mistake_analyzer import Issue, MistakeAnalyzer, MistakesAnalysis
from app.workers.services.qa_evaluator import QAEvaluation, QAEvaluator
from app.workers.services.transcription import WhisperTranscriber

logger = logging.getLogger(__name__)

SEGMENT_UUID_NAMESPACE = UUID("94a0ae9d-7f15-4a31-b348-5fec5f9c2c40")
MISTAKE_UUID_NAMESPACE = UUID("9cce7c90-2cbd-4ed1-8660-0fba27c0a048")
QA_UUID_NAMESPACE = UUID("2eebd494-e1f8-4d7c-aafd-92a0d0fb90c1")


class InterviewProcessingPipeline:
    """Executes the full processing pipeline: transcription → analysis → reports."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        storage_client: S3StorageClient | None = None,
        transcriber: WhisperTranscriber | None = None,
    ) -> None:
        self.session = session
        self.storage = storage_client or S3StorageClient()
        self.transcriber = transcriber or WhisperTranscriber()
        self.config = load_config(None)

    async def run(self, interview_id: UUID, job_id: UUID | None = None, *, rebuild: bool = False) -> None:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview:
            raise ValueError(f"Interview {interview_id} not found")
        job = await self._resolve_job(job_id, interview_id)
        logger.info("Starting processing pipeline for interview %s / job %s", interview_id, job.id)

        existing_segments: list[dict[str, Any]] = []
        reuse_transcripts = False
        if rebuild:
            existing_segments = await self._load_existing_segments(interview.id)
            reuse_transcripts = bool(existing_segments)
            logger.info(
                "Rebuild requested for %s. Found %d existing transcript segments",
                interview_id,
                len(existing_segments),
            )

        await self._prepare(job, interview, preserve_transcripts=reuse_transcripts)

        with tempfile.TemporaryDirectory(prefix="interview-") as temp_dir:
            media_path: Path | None = None
            segments: list[dict[str, Any]]
            try:
                if reuse_transcripts:
                    logger.info(
                        "Reusing %d transcript segments for interview %s",
                        len(existing_segments),
                        interview_id,
                    )
                    segments = existing_segments
                    interview.duration_sec = self._estimate_duration(segments)
                    await self._update_job(job, step="analysis", progress=Decimal("35.0"))
                    await self.session.commit()
                else:
                    media_path = await self._download_media(interview.media_uri, Path(temp_dir), interview_id)
                    result = await self._stage_transcription(job, interview, media_path)
                    segments = result["segments"]
                    duration = self._estimate_duration(segments)
                    interview.duration_sec = duration

                mistakes, qa_eval, mistakes_md, qa_md = await self._stage_analysis(job, interview, segments)
                study_guide, json_report = self._build_reports(mistakes, qa_eval, mistakes_md, qa_md)
                await self._persist_outputs(
                    interview.id,
                    mistakes,
                    qa_eval,
                    mistakes_md,
                    qa_md,
                    study_guide,
                    json_report,
                )

                await self._finalise(job, interview)
            except Exception as exc:
                logger.exception("Pipeline failed for interview %s: %s", interview_id, exc)
                await self._mark_failed(job, interview, str(exc))
                raise

    async def _prepare(
        self,
        job: models.Job,
        interview: models.Interview,
        *,
        preserve_transcripts: bool,
    ) -> None:
        await self._reset_outputs(interview.id, keep_transcripts=preserve_transcripts)
        await self._update_job(
            job,
            state=JobState.RUNNING,
            step="transcription",
            progress=Decimal("5.0"),
            started=True,
        )
        interview.status = InterviewStatus.processing
        await self.session.commit()

    async def _stage_transcription(
        self,
        job: models.Job,
        interview: models.Interview,
        media_path: Path,
    ) -> Dict[str, Any]:
        logger.info("Transcribing %s", media_path)
        result = await self.transcriber.transcribe(media_path)
        segments = result.get("segments") or []
        if not segments:
            raise RuntimeError("WhisperX returned no segments")
        await self._persist_transcripts(interview.id, segments)
        await self._update_job(job, step="analysis", progress=Decimal("35.0"))
        await self.session.commit()
        return result

    async def _stage_analysis(
        self,
        job: models.Job,
        interview: models.Interview,
        segments: Sequence[Dict[str, Any]],
    ) -> tuple[MistakesAnalysis, QAEvaluation, str, str]:
        models_cfg = self.config.get("models", {}) if isinstance(self.config, dict) else {}
        chunk_cfg = self.config.get("chunking", {}) if isinstance(self.config, dict) else {}

        mistakes_cfg = chunk_cfg.get("mistakes", {}) if isinstance(chunk_cfg, dict) else {}
        mistakes_analyzer = MistakeAnalyzer(
            model_name=models_cfg.get("mistakes") or settings.llm_model_default,
            chunk_duration_sec=self._optional_int(mistakes_cfg.get("chunk_duration_sec"), mistakes_cfg.get("enabled")),
            overlap_sec=int(mistakes_cfg.get("overlap_sec", 15) or 15),
            max_chunks=mistakes_cfg.get("max_chunks"),
            max_issues_hint=mistakes_cfg.get("max_issues_hint"),
        )
        mistakes = mistakes_analyzer.analyze_mistakes(list(segments))
        mistakes_report_text = mistakes_analyzer.generate_report(mistakes)
        mistakes_report_progress = Decimal("55.0")
        await self._update_job(job, step="qa_analysis", progress=mistakes_report_progress)
        await self.session.commit()

        qa_cfg = chunk_cfg.get("qa", {}) if isinstance(chunk_cfg, dict) else {}
        qa_evaluator = QAEvaluator(
            model_name=models_cfg.get("qa") or settings.llm_model_default,
            chunk_duration_sec=self._optional_int(qa_cfg.get("chunk_duration_sec"), qa_cfg.get("enabled")),
            overlap_sec=int(qa_cfg.get("overlap_sec", 15) or 15),
            max_chunks=qa_cfg.get("max_chunks"),
            max_items_hint=qa_cfg.get("max_items_hint"),
        )
        candidate_speaker = (mistakes.assumptions or {}).get("candidate_speaker")
        qa_eval = qa_evaluator.analyze_qa(list(segments), candidate_speaker=candidate_speaker)
        qa_report_text = qa_evaluator.generate_report(qa_eval)
        await self._update_job(job, step="reports", progress=Decimal("75.0"))
        await self.session.commit()

        self._store_model_runs(interview.id, mistakes, qa_eval)
        return mistakes, qa_eval, mistakes_report_text, qa_report_text

    async def _persist_outputs(
        self,
        interview_id: UUID,
        mistakes: MistakesAnalysis,
        qa_eval: QAEvaluation,
        mistakes_markdown: str,
        qa_markdown: str,
        study_guide: str,
        json_report: dict[str, Any],
    ) -> None:
        await self._persist_mistakes(interview_id, mistakes)
        await self._persist_qa(interview_id, qa_eval)
        await self._persist_summary(interview_id, mistakes, qa_eval, study_guide)
        await self._persist_reports(interview_id, mistakes_markdown, qa_markdown, study_guide, json_report)
        await self.session.commit()

    async def _finalise(self, job: models.Job, interview: models.Interview) -> None:
        await self._update_job(
            job,
            state=JobState.SUCCESS,
            step="complete",
            progress=Decimal("100.0"),
            finished=True,
        )
        interview.status = InterviewStatus.ready
        await self.session.commit()
        logger.info("Interview %s processed successfully", interview.id)

    async def _persist_transcripts(self, interview_id: UUID, segments: Sequence[Dict[str, Any]]) -> None:
        payload = self._prepare_segments_payload(interview_id, segments)
        await self.session.execute(delete(models.Transcript).where(models.Transcript.interview_id == interview_id))
        transcript = models.Transcript(interview_id=interview_id, segments=payload)
        self.session.add(transcript)

    async def _persist_mistakes(self, interview_id: UUID, mistakes: MistakesAnalysis) -> None:
        payload = self._prepare_mistakes_payload(interview_id, mistakes)
        await self.session.execute(
            delete(models.MistakeBundle).where(models.MistakeBundle.interview_id == interview_id)
        )
        bundle = models.MistakeBundle(interview_id=interview_id, items=payload)
        self.session.add(bundle)

    async def _persist_qa(self, interview_id: UUID, qa_eval: QAEvaluation) -> None:
        payload = self._prepare_qa_payload(interview_id, qa_eval)
        await self.session.execute(
            delete(models.QABundle).where(models.QABundle.interview_id == interview_id)
        )
        bundle = models.QABundle(interview_id=interview_id, items=payload)
        self.session.add(bundle)

    async def _persist_summary(
        self,
        interview_id: UUID,
        mistakes: MistakesAnalysis,
        qa_eval: QAEvaluation,
        study_guide: str,
    ) -> None:
        await self.session.execute(delete(models.Summary).where(models.Summary.interview_id == interview_id))
        config_threshold = float(self.config.get("qa_low_threshold", 6.0))
        weak_qas = [
            {
                "timestamp": item.timestamp,
                "topic": item.topic,
                "score": item.correctness_score,
                "question": item.question,
                "verdict": item.verdict,
                "improve": item.what_to_improve,
                "missing": item.missing_points,
            }
            for item in qa_eval.items
            if (item.correctness_score or 0) < config_threshold
        ]
        critical = [
            {
                "timestamp": issue.timestamp,
                "type": issue.type,
                "quote": issue.quote,
                "explanation": issue.explanation,
                "correction": issue.correction,
            }
            for issue in mistakes.issues
            if issue.severity.lower() == "high"
        ]
        dev_plan = self._extract_dev_plan(qa_eval, study_guide)
        summary = models.Summary(
            interview_id=interview_id,
            strengths=qa_eval.summary.top_strengths or [],
            gaps=qa_eval.summary.key_gaps or [],
            dev_plan=dev_plan,
            qa_avg=qa_eval.summary.average_score,
            weak_qas=weak_qas,
            critical_mistakes=critical,
        )
        self.session.add(summary)

    async def _persist_reports(
        self,
        interview_id: UUID,
        mistakes_markdown: str,
        qa_markdown: str,
        study_guide: str,
        json_report: dict[str, Any],
    ) -> None:
        await self.session.execute(delete(models.Report).where(models.Report.interview_id == interview_id))
        combined_markdown = "\n\n---\n\n".join([mistakes_markdown, qa_markdown, study_guide])
        reports = [
            models.Report(
                interview_id=interview_id,
                format="md",
                content_text=combined_markdown,
            ),
            models.Report(
                interview_id=interview_id,
                format="json",
                content_text=json.dumps(json_report, ensure_ascii=False, indent=2),
            ),
        ]
        self.session.add_all(reports)

    def _build_reports(
        self,
        mistakes: MistakesAnalysis,
        qa_eval: QAEvaluation,
        mistakes_markdown: str,
        qa_markdown: str,
    ) -> tuple[str, dict[str, Any]]:
        study_guide = self._build_study_guide(mistakes, qa_eval)
        json_payload = {
            "summary": {
                "average_score": qa_eval.summary.average_score,
                "total_questions": qa_eval.summary.total_questions,
                "strengths": qa_eval.summary.top_strengths,
                "gaps": qa_eval.summary.key_gaps,
            },
            "mistakes": [self._issue_to_dict(issue) for issue in mistakes.issues],
            "qa": {
                "items": [self._qa_item_to_dict(item) for item in qa_eval.items],
                "by_topic": qa_eval.summary.by_topic,
            },
        }
        return study_guide, json_payload

    def _build_study_guide(self, mistakes: MistakesAnalysis, qa_eval: QAEvaluation) -> str:
        threshold = float(self.config.get("qa_low_threshold", 6.0))
        max_hotspots = int((self.config.get("study_guide") or {}).get("max_qa_hotspots", 20))

        guide: List[str] = ["# План прокачки по результатам собеседования", ""]
        guide.append("## Hotspots")
        hotspots = [
            item
            for item in qa_eval.items
            if (item.correctness_score or 0) < threshold or (item.verdict or "").lower() in {"incorrect", "unclear"}
        ]
        hotspots = sorted(hotspots, key=lambda item: (item.correctness_score, item.timestamp))[:max_hotspots]
        if hotspots:
            guide.append("### Слабые ответы (Q&A)")
            for item in hotspots:
                guide.append(
                    f"- [{item.timestamp}] {item.topic} ({item.difficulty}) — {item.correctness_score}/10 ({item.verdict})"
                )
                guide.append(f"  Вопрос: {item.question}")
                guide.append(f"  Ответ: {item.answer_summary}")
                if item.ideal_answer:
                    guide.append(f"  Эталон: {item.ideal_answer}")
                if item.what_to_improve:
                    guide.append(f"  Подтянуть: {', '.join(item.what_to_improve)}")
                if item.missing_points:
                    guide.append(f"  Не хватило: {', '.join(item.missing_points)}")
        high_mistakes = [issue for issue in mistakes.issues if issue.severity.lower() == "high"]
        if high_mistakes:
            guide.append("")
            guide.append("### Критичные ошибки")
            for issue in high_mistakes:
                guide.append(f"- [{issue.timestamp}] {issue.type} — {issue.explanation}")
                guide.append(f'  Цитата: "{issue.quote}"')
                guide.append(f"  Правильно: {issue.correction}")
                if issue.tags:
                    guide.append(f"  Теги: {', '.join(issue.tags)}")

        topics = sorted(
            qa_eval.summary.by_topic or [],
            key=lambda topic: float(topic.get("avg_score", 0) or 0),
        )
        if topics:
            guide.append("")
            guide.append("## Темы для подтяжки")
            for topic in topics[:5]:
                name = topic.get("topic", "other")
                avg = topic.get("avg_score", 0)
                guide.append(f"- {name}: средний балл {avg}/10")

        if qa_eval.summary.top_strengths:
            guide.append("")
            guide.append("## Сильные стороны")
            guide.extend(f"- {item}" for item in qa_eval.summary.top_strengths)
        if qa_eval.summary.key_gaps:
            guide.append("")
        guide.append("## Ключевые пробелы")
        guide.extend(f"- {item}" for item in qa_eval.summary.key_gaps)

        return "\n".join(guide)

    def _extract_dev_plan(self, qa_eval: QAEvaluation, study_guide: str) -> List[str]:
        checklist: List[str] = []
        for item in qa_eval.items:
            checklist.extend(item.what_to_improve or [])
            checklist.extend(item.missing_points or [])
        deduped: List[str] = []
        seen: set[str] = set()
        for entry in checklist:
            normalized = entry.strip()
            if not normalized:
                continue
            key = normalized.lower()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(normalized)
        if not deduped and study_guide:
            for line in study_guide.splitlines():
                line = line.strip("- ").strip()
                if line and not line.startswith("#"):
                    deduped.append(line)
        return deduped[:20]

    async def _download_media(self, media_uri: str, directory: Path, interview_id: UUID | None = None) -> Path:
        bucket, key = self._parse_media_uri(media_uri)
        if bucket != settings.storage_bucket:
            logger.warning(
                "Media bucket mismatch for %s: expected %s, got %s",
                media_uri,
                settings.storage_bucket,
                bucket,
            )
        destination = directory / Path(key).name
        logger.info("Downloading media %s for interview %s", key, interview_id or "unknown")
        await self.storage.download_file(key=key, destination=destination)
        return destination

    async def _load_existing_segments(self, interview_id: UUID) -> list[dict[str, Any]]:
        transcript = await self.session.get(models.Transcript, interview_id)
        if not transcript or not transcript.segments:
            return []
        sorted_segments = sorted(
            transcript.segments,
            key=lambda item: float(item.get("start", 0) or 0),
        )
        return [
            {
                "start": float(segment.get("start", 0) or 0),
                "end": float(segment.get("end", 0) or 0),
                "speaker": segment.get("speaker"),
                "text": segment.get("text"),
                "confidence": segment.get("confidence"),
            }
            for segment in sorted_segments
        ]

    async def _resolve_job(self, job_id: UUID | None, interview_id: UUID) -> models.Job:
        if job_id:
            job = await self.session.get(models.Job, job_id)
            if job:
                return job
        stmt = (
            select(models.Job)
            .where(models.Job.interview_id == interview_id)
            .order_by(models.Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            raise ValueError(f"Job for interview {interview_id} not found")
        return job

    async def _update_job(
        self,
        job: models.Job,
        *,
        state: JobState | None = None,
        step: str | None = None,
        progress: Decimal | None = None,
        started: bool = False,
        finished: bool = False,
    ) -> None:
        now = datetime.now(timezone.utc)
        if state:
            job.state = state
        if step:
            job.current_step = step
        if progress is not None:
            job.progress = float(progress)
        if started and job.started_at is None:
            job.started_at = now
        if finished:
            job.finished_at = now
        await self.session.flush()

    async def _mark_failed(self, job: models.Job, interview: models.Interview, error: str) -> None:
        await self.session.rollback()
        job.state = JobState.FAILED
        job.error = error[:512]
        # Avoid triggering lazy-load after rollback: read cached value from __dict__
        cached_step = job.__dict__.get("current_step")
        job.current_step = cached_step or "failed"
        job.finished_at = datetime.now(timezone.utc)
        interview.status = InterviewStatus.failed
        await self.session.commit()

    async def _reset_outputs(self, interview_id: UUID, *, keep_transcripts: bool) -> None:
        model_classes: list[Any] = [
            models.QABundle,
            models.MistakeBundle,
            models.Summary,
            models.Report,
            models.ModelRun,
        ]
        if not keep_transcripts:
            model_classes.append(models.Transcript)
        for model_cls in model_classes:
            await self.session.execute(delete(model_cls).where(model_cls.interview_id == interview_id))

    def _store_model_runs(self, interview_id: UUID, mistakes: MistakesAnalysis, qa_eval: QAEvaluation) -> None:
        transcript_repr = "\n".join(
            issue.quote for issue in mistakes.issues if issue.quote
        ) + "\n" + "\n".join(item.question for item in qa_eval.items if item.question)
        base_provider = settings.llm_provider or "gemini"
        runs = [
            models.ModelRun(
                interview_id=interview_id,
                provider=base_provider,
                model=(self.config.get("models") or {}).get("mistakes") or settings.llm_model_default,
                prompt_hash=self._hash_payload("mistakes", transcript_repr),
                cost=0.0,
                tokens_in=0,
                tokens_out=0,
            ),
            models.ModelRun(
                interview_id=interview_id,
                provider=base_provider,
                model=(self.config.get("models") or {}).get("qa") or settings.llm_model_default,
                prompt_hash=self._hash_payload("qa", transcript_repr),
                cost=0.0,
                tokens_in=0,
                tokens_out=0,
            ),
        ]
        self.session.add_all(runs)

    def _estimate_duration(self, segments: Sequence[Dict[str, Any]]) -> int:
        if not segments:
            return 0
        last_end = max(float(segment.get("end", 0) or 0) for segment in segments)
        return int(last_end)

    def _parse_media_uri(self, uri: str) -> tuple[str, str]:
        if not uri.startswith("s3://"):
            raise ValueError(f"Unsupported media URI: {uri}")
        without_scheme = uri[5:]
        bucket, _, key = without_scheme.partition("/")
        if not bucket or not key:
            raise ValueError(f"Malformed media URI: {uri}")
        return bucket, key

    def _optional_int(self, value: Any, enabled: Any) -> int | None:
        if not enabled:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _timestamp_to_seconds(self, timestamp: str) -> float:
        try:
            parts = timestamp.strip().split(":")
            if len(parts) == 3:
                hours, minutes, seconds = parts
                return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
            if len(parts) == 2:
                minutes, seconds = parts
                return int(minutes) * 60 + float(seconds)
            return float(timestamp)
        except Exception:
            return 0.0

    def _normalize_severity(self, severity: str) -> str:
        mapping = {
            "high": MistakeSeverity.high.value,
            "medium": MistakeSeverity.med.value,
            "med": MistakeSeverity.med.value,
            "low": MistakeSeverity.low.value,
        }
        return mapping.get(severity.lower(), MistakeSeverity.med.value)

    def _extract_confidence(self, segment: Dict[str, Any]) -> float | None:
        for key in ("confidence", "avg_logprob"):
            try:
                value = segment.get(key)
                if value is not None:
                    return float(value)
            except (TypeError, ValueError):
                continue
        return None

    def _issue_to_dict(self, issue: Issue) -> dict[str, Any]:
        return {
            "type": issue.type,
            "timestamp": issue.timestamp,
            "quote": issue.quote,
            "explanation": issue.explanation,
            "correction": issue.correction,
            "severity": issue.severity,
            "tags": issue.tags,
        }

    def _qa_item_to_dict(self, item: Any) -> dict[str, Any]:
        return {
            "timestamp": item.timestamp,
            "topic": item.topic,
            "difficulty": item.difficulty,
            "question": item.question,
            "answer_summary": item.answer_summary,
            "ideal_answer": item.ideal_answer,
            "correctness_score": item.correctness_score,
            "verdict": item.verdict,
            "what_to_improve": item.what_to_improve,
            "missing_points": item.missing_points,
            "followup_recommendations": item.followup_recommendations,
        }

    def _hash_payload(self, namespace: str, payload: str) -> str:
        from hashlib import sha256

        body = json.dumps({"ns": namespace, "payload": payload}, ensure_ascii=False).encode("utf-8")
        return sha256(body).hexdigest()

    def _prepare_mistakes_payload(
        self,
        interview_id: UUID,
        mistakes: MistakesAnalysis,
    ) -> list[dict[str, Any]]:
        prepared: list[dict[str, Any]] = []
        for index, issue in enumerate(mistakes.issues):
            severity = self._normalize_severity(issue.severity)
            timecode = self._timestamp_to_seconds(issue.timestamp)
            prepared.append(
                {
                    "id": str(self._mistake_uuid(interview_id, index, issue.type, issue.timestamp, issue.quote)),
                    "title": issue.type,
                    "severity": severity,
                    "tags": issue.tags or [],
                    "quote": issue.quote,
                    "correction": issue.correction,
                    "timecode": timecode,
                    "timestamp": issue.timestamp,
                    "explanation": issue.explanation,
                }
            )
        return prepared

    def _prepare_qa_payload(
        self,
        interview_id: UUID,
        qa_eval: QAEvaluation,
    ) -> list[dict[str, Any]]:
        prepared: list[dict[str, Any]] = []
        for index, item in enumerate(qa_eval.items):
            timecode = self._timestamp_to_seconds(item.timestamp)
            prepared.append(
                {
                    "id": str(self._qa_uuid(interview_id, index, item.question, item.timestamp)),
                    "question": item.question,
                    "candidate_answer": item.answer_summary,
                    "right_answer": item.ideal_answer,
                    "value": float(item.correctness_score or 0.0),
                    "topic": item.topic,
                    "timecode": timecode,
                    "timestamp": item.timestamp,
                    "verdict": item.verdict,
                    "what_to_improve": item.what_to_improve or [],
                    "missing_points": item.missing_points or [],
                    "followup_recommendations": item.followup_recommendations or [],
                }
            )
        return prepared

    def _prepare_segments_payload(
        self,
        interview_id: UUID,
        segments: Sequence[Dict[str, Any]],
    ) -> list[dict[str, Any]]:
        prepared: list[dict[str, Any]] = []
        for index, segment in enumerate(segments):
            start = float(segment.get("start", 0) or 0)
            end = float(segment.get("end", 0) or 0)
            text = str(segment.get("text", ""))
            payload = {
                "id": segment.get("id") or str(self._segment_uuid(interview_id, index, start, end, text)),
                "start": start,
                "end": end,
                "speaker": str(segment.get("speaker", "Unknown")),
                "text": text,
                "confidence": self._extract_confidence(segment),
            }
            prepared.append(payload)
        return prepared

    def _segment_uuid(
        self,
        interview_id: UUID,
        index: int,
        start: float,
        end: float,
        text: str,
    ) -> UUID:
        basis = f"{interview_id}:{index}:{start}:{end}:{text}"
        return uuid5(SEGMENT_UUID_NAMESPACE, basis)

    def _mistake_uuid(
        self,
        interview_id: UUID,
        index: int,
        title: str,
        timestamp: str,
        quote: str,
    ) -> UUID:
        basis = f"{interview_id}:{index}:{title}:{timestamp}:{quote}"
        return uuid5(MISTAKE_UUID_NAMESPACE, basis)

    def _qa_uuid(
        self,
        interview_id: UUID,
        index: int,
        question: str,
        timestamp: str,
    ) -> UUID:
        basis = f"{interview_id}:{index}:{question}:{timestamp}"
        return uuid5(QA_UUID_NAMESPACE, basis)


async def run_pipeline(interview_id: UUID, job_id: UUID | None = None, *, rebuild: bool = False) -> None:
    from app.db.session import SessionLocal

    async with SessionLocal() as session:
        pipeline = InterviewProcessingPipeline(session=session)
        await pipeline.run(interview_id=interview_id, job_id=job_id, rebuild=rebuild)
