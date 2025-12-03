from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

logger = logging.getLogger(__name__)

load_dotenv()


@dataclass
class QAItem:
    timestamp: str
    topic: str
    difficulty: str
    question: str
    answer_summary: str
    correctness_score: float
    verdict: str
    ideal_answer: str = ""
    what_to_improve: List[str] = field(default_factory=list)
    missing_points: List[str] = field(default_factory=list)
    followup_recommendations: List[str] = field(default_factory=list)


@dataclass
class QASummary:
    average_score: float
    total_questions: int
    by_topic: List[Dict[str, Any]] = field(default_factory=list)
    top_strengths: List[str] = field(default_factory=list)
    key_gaps: List[str] = field(default_factory=list)


@dataclass
class QAEvaluation:
    items: List[QAItem]
    summary: QASummary
    assumptions: Dict[str, Any] = field(default_factory=dict)


class QAEvaluator:
    """LLM powered evaluator that extracts Q&A pairs and scores answers."""

    def __init__(
        self,
        model_name: str = "gemini-2.0-flash",
        *,
        chunk_duration_sec: Optional[int] = None,
        overlap_sec: int = 15,
        max_chunks: Optional[int] = None,
        max_items_hint: Optional[int] = None,
    ) -> None:
        if not os.getenv("GOOGLE_API_KEY"):
            logger.warning("GOOGLE_API_KEY is not set; QAEvaluator may fail.")
        self.llm = ChatGoogleGenerativeAI(
            model=model_name,
            temperature=0.1,
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )
        self.chunk_duration_sec = chunk_duration_sec if (chunk_duration_sec or 0) > 0 else None
        self.overlap_sec = max(0, overlap_sec)
        self.max_chunks = max_chunks
        self.max_items_hint = max_items_hint
        self.system_prompt = self._build_system_prompt()

    def analyze_qa(
        self,
        segments: List[Dict[str, Any]],
        *,
        candidate_speaker: str | None = None,
    ) -> QAEvaluation:
        if not self.chunk_duration_sec:
            return self._analyze_single_pass(segments, candidate_speaker)
        return self._analyze_chunked(segments, candidate_speaker)

    def generate_report(self, evaluation: QAEvaluation) -> str:
        lines = ["# Оценка ответов кандидата по вопросам интервьюера", ""]
        summary = evaluation.summary
        lines.append("## Итоговая сводка")
        lines.append(f"- Вопросов: {summary.total_questions}")
        lines.append(f"- Средний балл: {summary.average_score:.2f}/10")
        if summary.top_strengths:
            lines.append("")
            lines.append("### Сильные стороны")
            lines.extend(f"- {item}" for item in summary.top_strengths)
        if summary.key_gaps:
            lines.append("")
            lines.append("### Ключевые пробелы")
            lines.extend(f"- {item}" for item in summary.key_gaps)
        if summary.by_topic:
            lines.append("")
            lines.append("### По темам")
            for topic in summary.by_topic:
                lines.append(
                    f"- {topic.get('topic', 'other')}: {topic.get('avg_score', 0)}/10 "
                    f"(вопросов: {topic.get('count', 0)}, приоритет: {topic.get('priority')})"
                )
        lines.append("")
        lines.append("## Детальный разбор")
        for item in evaluation.items:
            lines.append(
                f"- [{item.timestamp}] {item.topic} ({item.difficulty}) — {item.correctness_score}/10 ({item.verdict})"
            )
            lines.append(f"  Вопрос: {item.question}")
            lines.append(f"  Ответ кандидата: {item.answer_summary}")
            if item.ideal_answer:
                lines.append(f"  Эталон: {item.ideal_answer}")
            if item.what_to_improve:
                lines.append(f"  Улучшить: {', '.join(item.what_to_improve)}")
            if item.missing_points:
                lines.append(f"  Не хватило: {', '.join(item.missing_points)}")
            if item.followup_recommendations:
                lines.append(f"  Follow-up: {', '.join(item.followup_recommendations)}")
            lines.append("")
        return "\n".join(lines)

    def _build_system_prompt(self) -> str:
        base = (
            "Ты — ведущий технический интервьюер. Найди вопросы интервьюера и оцени ответы кандидата.\n"
            "Для каждого Q&A укажи тему, сложность, сделай краткий summary ответа, эталон, поставь оценку 0-10, "
            "вердикт (correct|partially_correct|incorrect|unclear) и рекомендации. "
            "Всегда отвечай на языке транскрипта (по умолчанию русском); все текстовые поля "
            "(question, answer_summary, ideal_answer, рекомендации) пиши на языке транскрипта, "
            "а enum-значения оставляй как в схеме.\n"
        )
        constraints = ""
        if isinstance(self.max_items_hint, int) and self.max_items_hint > 0:
            constraints = (
                f"Ограничение: не более {self.max_items_hint} Q&A элементов. Делай тексты краткими (<200 символов).\n"
            )
        schema = (
            "Ответ строго в JSON без markdown. Схема:\n"
            "{\n"
            '  "assumptions": { "candidate_speaker": "SPEAKER_01", "interviewer_speakers": ["SPEAKER_00"], "confidence": 0.9 },\n'
            '  "summary": {\n'
            '    "average_score": 7.2,\n'
            '    "total_questions": 12,\n'
            '    "by_topic": [ {"topic": "system_design", "count": 4, "avg_score": 6.5, "priority": "high"} ],\n'
            '    "top_strengths": ["..."],\n'
            '    "key_gaps": ["..."]\n'
            "  },\n"
            '  "items": [\n'
            '    {\n'
            '      "timestamp": "MM:SS",\n'
            '      "topic": "algorithms|system_design|python|db|infra|security|ml|devops|testing|communication|other",\n'
            '      "difficulty": "easy|medium|hard",\n'
            '      "question": "вопрос интервьюера",\n'
            '      "answer_summary": "краткое содержание ответа кандидата",\n'
            '      "ideal_answer": "краткая эталонная формулировка",\n'
            '      "correctness_score": 0-10,\n'
            '      "verdict": "correct|partially_correct|incorrect|unclear",\n'
            '      "what_to_improve": ["..."],\n'
            '      "missing_points": ["..."],\n'
            '      "followup_recommendations": ["..."]\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )
        return base + constraints + schema

    def _analyze_single_pass(
        self,
        segments: List[Dict[str, Any]],
        candidate_speaker: str | None,
    ) -> QAEvaluation:
        transcript = self._format_transcript(segments)
        prompt_suffix = ""
        if candidate_speaker:
            prompt_suffix = f"\nКандидат — {candidate_speaker}. Используй это при анализе."
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(
                content=(
                    "Ниже транскрипт собеседования. Выдели Q&A, оцени ответы кандидата и верни JSON.\n\n"
                    f"{transcript}{prompt_suffix}"
                )
            ),
        ]
        response = self.llm.invoke(messages)
        return self._parse_response(response.content, transcript)

    def _analyze_chunked(
        self,
        segments: List[Dict[str, Any]],
        candidate_speaker: str | None,
    ) -> QAEvaluation:
        chunks = self._chunk_segments(segments, self.chunk_duration_sec or 0, self.overlap_sec)
        if self.max_chunks:
            chunks = chunks[: self.max_chunks]

        all_items: List[QAItem] = []
        summaries: List[QASummary] = []
        best_assumptions: Dict[str, Any] = {}
        best_confidence = -1.0

        for idx, chunk in enumerate(chunks, start=1):
            transcript = self._format_transcript(chunk)
            prompt_suffix = ""
            if candidate_speaker:
                prompt_suffix = f"\nКандидат — {candidate_speaker}. Используй это при анализе."
            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(
                    content=(
                        f"Это часть {idx} из {len(chunks)} транскрипта. Анализируй только её. Верни JSON.\n\n"
                        f"{transcript}{prompt_suffix}"
                    )
                ),
            ]
            try:
                response = self.llm.invoke(messages)
                parsed = self._parse_response(response.content, transcript)
            except json.JSONDecodeError as exc:  # pragma: no cover
                logger.warning("Failed to parse QA chunk %s: %s", idx, exc)
                continue

            all_items.extend(parsed.items)
            summaries.append(parsed.summary)
            assumptions = parsed.assumptions or {}
            if assumptions:
                conf = float(assumptions.get("confidence", 0) or 0)
                if conf > best_confidence and assumptions.get("candidate_speaker"):
                    best_confidence = conf
                    best_assumptions = assumptions

        combined_summary = self._merge_summaries(summaries)
        return QAEvaluation(
            items=self._dedup_items(all_items),
            summary=combined_summary,
            assumptions=best_assumptions,
        )

    def _parse_response(self, raw_text: str, transcript_chunk: str) -> QAEvaluation:
        data = self._load_json(raw_text, transcript_chunk)
        items_payload = data.get("items")
        if items_payload is None and isinstance(data, list):
            items_payload = data
        items: List[QAItem] = []
        for entry in items_payload or []:
            if not isinstance(entry, dict):
                continue
            items.append(
                QAItem(
                    timestamp=str(entry.get("timestamp", "00:00")),
                    topic=str(entry.get("topic", "other")),
                    difficulty=str(entry.get("difficulty", "medium")),
                    question=str(entry.get("question", "")),
                    answer_summary=str(entry.get("answer_summary", "")),
                    correctness_score=float(entry.get("correctness_score", 0) or 0),
                    verdict=str(entry.get("verdict", "unclear")),
                    ideal_answer=str(entry.get("ideal_answer", "")),
                    what_to_improve=[str(x) for x in (entry.get("what_to_improve") or [])],
                    missing_points=[str(x) for x in (entry.get("missing_points") or [])],
                    followup_recommendations=[str(x) for x in (entry.get("followup_recommendations") or [])],
                )
            )
        summary_payload = data.get("summary") or {}
        summary = QASummary(
            average_score=float(summary_payload.get("average_score", 0) or 0),
            total_questions=int(summary_payload.get("total_questions", len(items)) or len(items)),
            by_topic=[dict(topic) for topic in (summary_payload.get("by_topic") or [])],
            top_strengths=[str(item) for item in (summary_payload.get("top_strengths") or [])],
            key_gaps=[str(item) for item in (summary_payload.get("key_gaps") or [])],
        )
        assumptions = data.get("assumptions") if isinstance(data, dict) else {}
        if not isinstance(assumptions, dict):
            assumptions = {}
        return QAEvaluation(items=items, summary=summary, assumptions=assumptions)

    def _load_json(self, raw_text: str, transcript_chunk: str) -> Dict[str, Any]:
        content = self._extract_json(raw_text)
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.debug("Primary QA parse failed, retrying with stricter prompt")
            retry_messages = [
                SystemMessage(
                    content=self.system_prompt
                    + "\n\nСТРОГО верни валидный JSON без markdown. Не более 40 элементов. Строки <200 символов."
                ),
                HumanMessage(
                    content=(
                        "Ниже тот же транскрипт. Верни корректный JSON согласно схеме.\n\n"
                        f"{transcript_chunk}"
                    )
                ),
            ]
            retry = self.llm.invoke(retry_messages)
            return json.loads(self._extract_json(retry.content))

    def _extract_json(self, response_content: str) -> str:
        content = (response_content or "").strip()
        start = content.find("```json")
        if start != -1:
            content = content[start + 7 :]
        else:
            start = content.find("```")
            if start != -1:
                content = content[start + 3 :]
        end = content.rfind("```")
        if end != -1:
            content = content[:end]
        content = content.strip()
        return self._find_balanced_block(content)

    def _find_balanced_block(self, text: str) -> str:
        for opener, closer in (("{", "}"), ("[", "]")):
            start = text.find(opener)
            if start == -1:
                continue
            depth = 0
            in_string = False
            escape = False
            for idx in range(start, len(text)):
                char = text[idx]
                if in_string:
                    if escape:
                        escape = False
                    elif char == "\\":
                        escape = True
                    elif char == '"':
                        in_string = False
                    continue
                if char == '"':
                    in_string = True
                    continue
                if char == opener:
                    depth += 1
                elif char == closer:
                    depth -= 1
                    if depth == 0:
                        return text[start : idx + 1].strip()
        return text.strip()

    def _format_transcript(self, segments: List[Dict[str, Any]]) -> str:
        lines = []
        for segment in segments:
            text = (segment.get("text") or "").strip()
            if not text:
                continue
            speaker = segment.get("speaker", "Unknown")
            start = float(segment.get("start", 0) or 0)
            minutes = int(start // 60)
            seconds = int(start % 60)
            lines.append(f"[{minutes:02d}:{seconds:02d}] {speaker}: {text}")
        return "\n".join(lines)

    def _chunk_segments(
        self,
        segments: List[Dict[str, Any]],
        chunk_sec: int,
        overlap_sec: int,
    ) -> List[List[Dict[str, Any]]]:
        if not segments or chunk_sec <= 0:
            return [segments]
        chunks: List[List[Dict[str, Any]]] = []
        current: List[Dict[str, Any]] = []
        window_start = float(segments[0].get("start", 0) or 0)
        for segment in segments:
            start = float(segment.get("start", 0) or 0)
            if start - window_start < chunk_sec:
                current.append(segment)
            else:
                if current:
                    chunks.append(current)
                window_start = start - max(0, overlap_sec)
                current = [segment]
        if current:
            chunks.append(current)
        return chunks

    def _dedup_items(self, items: List[QAItem]) -> List[QAItem]:
        seen: set[Tuple[str, str]] = set()
        unique: List[QAItem] = []
        for item in items:
            key = (item.timestamp.strip(), item.question.strip())
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    def _merge_summaries(self, summaries: List[QASummary]) -> QASummary:
        if not summaries:
            return QASummary(average_score=0.0, total_questions=0)
        total_questions = sum(summary.total_questions for summary in summaries)
        if total_questions == 0:
            average_score = 0.0
        else:
            weighted_sum = sum(summary.average_score * summary.total_questions for summary in summaries)
            average_score = weighted_sum / total_questions

        topic_map: Dict[str, Dict[str, Any]] = {}
        strengths: List[str] = []
        gaps: List[str] = []
        for summary in summaries:
            strengths.extend(summary.top_strengths)
            gaps.extend(summary.key_gaps)
            for topic in summary.by_topic:
                name = topic.get("topic", "other")
                entry = topic_map.setdefault(
                    name,
                    {"topic": name, "count": 0, "avg_score": 0.0, "priority": topic.get("priority", "medium")},
                )
                count = int(topic.get("count", 0) or 0)
                score = float(topic.get("avg_score", 0) or 0)
                entry["avg_score"] = (
                    (entry["avg_score"] * entry["count"] + score * count) / (entry["count"] + count or 1)
                )
                entry["count"] += count
                entry["priority"] = topic.get("priority", entry["priority"])
        return QASummary(
            average_score=average_score,
            total_questions=total_questions,
            by_topic=list(topic_map.values()),
            top_strengths=strengths,
            key_gaps=gaps,
        )
