from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any, Dict

import whisperx

logger = logging.getLogger(__name__)


class WhisperTranscriber:
    """Wrapper around WhisperX transcription + diarization used in workers."""

    def __init__(
        self,
        model_name: str = "large-v2",
        device: str | None = None,
        compute_type: str = "int8",
        batch_size: int = 16,
        hf_token_env: str = "HF_TOKEN",
    ) -> None:
        self.model_name = model_name
        self.device = device or ("cuda" if _has_cuda() else "cpu")
        self.compute_type = compute_type
        self.batch_size = batch_size
        self.hf_token_env = hf_token_env

    async def transcribe(self, media_path: Path) -> Dict[str, Any]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._run_pipeline, media_path)

    def _run_pipeline(self, media_path: Path) -> Dict[str, Any]:
        logger.info("Starting WhisperX transcription for %s", media_path)
        audio = whisperx.load_audio(str(media_path))

        asr_model = whisperx.load_model(
            self.model_name,
            self.device,
            compute_type=self.compute_type,
        )
        result = asr_model.transcribe(audio, batch_size=self.batch_size)
        logger.info("Transcription finished, aligning segments")

        align_model, metadata = whisperx.load_align_model(
            language_code=result["language"],
            device=self.device,
        )
        result = whisperx.align(
            result["segments"],
            align_model,
            metadata,
            audio,
            self.device,
            return_char_alignments=False,
        )
        logger.info("Alignment finished, running diarization")

        hf_token = os.getenv(self.hf_token_env)
        diarize_pipeline = whisperx.diarize.DiarizationPipeline(
            use_auth_token=hf_token,
            device=self.device,
        )
        diarize_segments = diarize_pipeline(audio)
        result = whisperx.assign_word_speakers(diarize_segments, result)
        logger.info("Diarization completed for %s", media_path)
        return result


def _has_cuda() -> bool:
    try:
        import torch  # type: ignore

        return bool(torch.cuda.is_available())
    except Exception:  # pragma: no cover - optional dependency
        return False
