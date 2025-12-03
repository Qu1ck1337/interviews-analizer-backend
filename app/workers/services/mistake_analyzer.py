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
class Issue:
    type: str
    timestamp: str
    quote: str
    explanation: str
    correction: str
    severity: str
    tags: List[str] = field(default_factory=list)


@dataclass
class MistakesAnalysis:
    issues: List[Issue]
    assumptions: Dict[str, Any] = field(default_factory=dict)


class MistakeAnalyzer:
    """LLM powered analyzer that extracts mistakes from candidate answers."""

    def __init__(
        self,
        model_name: str = "gemini-2.0-flash",
        *,
        chunk_duration_sec: Optional[int] = None,
        overlap_sec: int = 15,
        max_chunks: Optional[int] = None,
        max_issues_hint: Optional[int] = None,
    ) -> None:
        if not os.getenv("GOOGLE_API_KEY"):
            logger.warning("GOOGLE_API_KEY is not set; MistakeAnalyzer may fail.")
        self.llm = ChatGoogleGenerativeAI(
            model=model_name,
            temperature=0.1,
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )
        self.chunk_duration_sec = chunk_duration_sec if (chunk_duration_sec or 0) > 0 else None
        self.overlap_sec = max(0, overlap_sec)
        self.max_chunks = max_chunks
        self.max_issues_hint = max_issues_hint
        self.system_prompt = self._build_system_prompt()

    def analyze_mistakes(self, segments: List[Dict[str, Any]]) -> MistakesAnalysis:
        if not self.chunk_duration_sec:
            return self._analyze_single_pass(segments)
        return self._analyze_chunked(segments)

    def generate_report(self, analysis: MistakesAnalysis) -> str:
        issues = analysis.issues or []
        severity_order = {"high": 0, "medium": 1, "low": 2}
        issues_sorted = sorted(issues, key=lambda item: (severity_order.get(item.severity.lower(), 1), item.timestamp))
        report = ["# Ошибки и неточности в ответах кандидата", ""]

        candidate = analysis.assumptions.get("candidate_speaker")
        if candidate:
            conf = analysis.assumptions.get("confidence")
            suffix = f" (доверие {conf})" if conf is not None else ""
            report.append(f"Предположительный кандидат: {candidate}{suffix}")
            report.append("")

        counters: Dict[str, int] = {"high": 0, "medium": 0, "low": 0}
        by_type: Dict[str, int] = {}
        for issue in issues_sorted:
            sev = issue.severity.lower()
            counters[sev] = counters.get(sev, 0) + 1
            by_type[issue.type] = by_type.get(issue.type, 0) + 1

        report.append("## Итоговая сводка")
        report.append(f"- High: {counters.get('high', 0)}")
        report.append(f"- Medium: {counters.get('medium', 0)}")
        report.append(f"- Low: {counters.get('low', 0)}")
        report.append("")

        if by_type:
            report.append("### По типам")
            for issue_type, count in sorted(by_type.items(), key=lambda item: -item[1]):
                report.append(f"- {issue_type}: {count}")
            report.append("")

        def _format_issue(item: Issue) -> List[str]:
            block = [f"- [{item.timestamp}] {item.type} ({item.severity}) — {item.explanation}"]
            if item.quote:
                block.append(f'  Фраза: "{item.quote}"')
            if item.correction:
                block.append(f"  Правильно: {item.correction}")
            if item.tags:
                block.append(f"  Теги: {', '.join(item.tags)}")
            return block

        groups = [
            ("High", [issue for issue in issues_sorted if issue.severity.lower() == "high"]),
            ("Medium", [issue for issue in issues_sorted if issue.severity.lower() == "medium"]),
            ("Low", [issue for issue in issues_sorted if issue.severity.lower() == "low"]),
        ]
        for title, items in groups:
            if not items:
                continue
            report.append(f"## {title} severity")
            for issue in items:
                report.extend(_format_issue(issue))
            report.append("")

        if not issues_sorted:
            report.append("Нет явных ошибок или неточностей, отличная работа!")

        return "\n".join(report)

    def _build_system_prompt(self) -> str:
        base_rules = (
            "Ты — опытный технический интервьюер. Найди ошибки, неточности, пробелы в ответах кандидата. "
            "Игнорируй реплики интервьюера. Для каждой проблемы укажи тип, таймкод, цитату, объяснение, корректировку, "
            "серьёзность (high|medium|low) и 1-3 тематических тегов. "
            "Всегда отвечай на языке транскрипта (по умолчанию русском); все текстовые поля (quote, explanation, "
            "correction, tags) формулируй на языке транскрипта, а enum-значения оставляй как в схеме.\n"
        )
        constraints = ""
        if isinstance(self.max_issues_hint, int) and self.max_issues_hint > 0:
            constraints = (
                f"Ограничение: не более {self.max_issues_hint} пунктов. "
                "Делай объяснения и рекомендации лаконичными.\n"
            )
        schema = (
            "Ответ должен быть СТРОГО валидным JSON без markdown. Схема:\n"
            "{\n"
            '  "assumptions": { "candidate_speaker": "SPEAKER_01", "confidence": 0.9 },\n'
            '  "issues": [\n'
            '    {\n'
            '      "type": "factual_error",\n'
            '      "timestamp": "MM:SS",\n'
            '      "quote": "точная цитата",\n'
            '      "explanation": "почему неверно",\n'
            '      "correction": "как правильно",\n'
            '      "severity": "high|medium|low",\n'
            '      "tags": ["topic"]\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )
        return base_rules + constraints + schema

    def _analyze_single_pass(self, segments: List[Dict[str, Any]]) -> MistakesAnalysis:
        transcript = self._format_transcript(segments)
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(
                content=(
                    "Ниже транскрипт собеседования. Найди проблемы только в ответах кандидата.\n\n"
                    f"{transcript}"
                )
            ),
        ]
        response = self.llm.invoke(messages)
        return self._parse_response(response.content, transcript)

    def _analyze_chunked(self, segments: List[Dict[str, Any]]) -> MistakesAnalysis:
        chunks = self._chunk_segments(segments, self.chunk_duration_sec or 0, self.overlap_sec)
        if self.max_chunks:
            chunks = chunks[: self.max_chunks]

        all_issues: List[Issue] = []
        best_assumptions: Dict[str, Any] = {}
        best_confidence = -1.0

        for idx, chunk in enumerate(chunks, start=1):
            transcript = self._format_transcript(chunk)
            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(
                    content=(
                        f"Это часть {idx} из {len(chunks)} транскрипта. Анализируй только её. Верни корректный JSON.\n\n"
                        f"{transcript}"
                    )
                ),
            ]
            try:
                response = self.llm.invoke(messages)
                parsed = self._parse_response(response.content, transcript)
            except json.JSONDecodeError as exc:  # pragma: no cover - defensive logging
                logger.warning("Failed to parse chunk %s: %s", idx, exc)
                continue

            all_issues.extend(parsed.issues)
            assumptions = parsed.assumptions or {}
            if assumptions:
                conf = float(assumptions.get("confidence", 0) or 0)
                if conf > best_confidence and assumptions.get("candidate_speaker"):
                    best_confidence = conf
                    best_assumptions = assumptions

        return MistakesAnalysis(issues=self._dedup_issues(all_issues), assumptions=best_assumptions)

    def _parse_response(self, raw_text: str, transcript_chunk: str) -> MistakesAnalysis:
        data = self._load_json(raw_text, transcript_chunk)
        raw_issues = data.get("issues")
        if raw_issues is None and isinstance(data, list):
            raw_issues = data
        issues: List[Issue] = []
        for entry in raw_issues or []:
            if not isinstance(entry, dict):
                continue
            issues.append(
                Issue(
                    type=str(entry.get("type", "unspecified")),
                    timestamp=str(entry.get("timestamp", "00:00")),
                    quote=str(entry.get("quote", "")),
                    explanation=str(entry.get("explanation", "")),
                    correction=str(entry.get("correction", "")),
                    severity=str(entry.get("severity", "medium")),
                    tags=[str(tag) for tag in (entry.get("tags") or [])],
                )
            )
        assumptions = data.get("assumptions") if isinstance(data, dict) else {}
        if not isinstance(assumptions, dict):
            assumptions = {}
        return MistakesAnalysis(issues=self._dedup_issues(issues), assumptions=assumptions)

    def _load_json(self, raw_text: str, transcript_chunk: str) -> Dict[str, Any]:
        content = self._extract_json(raw_text)
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.debug("Primary parse failed, retrying with stricter prompt")
            retry_messages = [
                SystemMessage(
                    content=self.system_prompt
                    + "\n\nСТРОГО верни валидный JSON без markdown. Не более 20 issues. Строки <200 символов."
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
            in_str = False
            escape = False
            for idx in range(start, len(text)):
                char = text[idx]
                if in_str:
                    if escape:
                        escape = False
                    elif char == "\\":
                        escape = True
                    elif char == '"':
                        in_str = False
                    continue
                if char == '"':
                    in_str = True
                    continue
                if char == opener:
                    depth += 1
                elif char == closer:
                    depth -= 1
                    if depth == 0:
                        return text[start : idx + 1].strip()
        return text.strip()

    def _format_transcript(self, segments: List[Dict[str, Any]]) -> str:
        formatted = []
        for segment in segments:
            text = (segment.get("text") or "").strip()
            if not text:
                continue
            speaker = segment.get("speaker", "Unknown")
            start = float(segment.get("start", 0) or 0)
            minutes = int(start // 60)
            seconds = int(start % 60)
            formatted.append(f"[{minutes:02d}:{seconds:02d}] {speaker}: {text}")
        return "\n".join(formatted)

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

    def _dedup_issues(self, issues: List[Issue]) -> List[Issue]:
        seen: set[Tuple[str, str]] = set()
        unique: List[Issue] = []
        for issue in issues:
            key = (issue.timestamp.strip(), issue.quote.strip())
            if key in seen:
                continue
            seen.add(key)
            unique.append(issue)
        return unique
