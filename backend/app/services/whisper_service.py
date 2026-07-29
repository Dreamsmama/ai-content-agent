"""
Whisper Service — 语音转文字（含时间戳分段）。

WHISPER_ENABLED=true  → 本地 openai-whisper
WHISPER_ENABLED=false → Mock 分段（默认）
"""
from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

_whisper_model = None


def _load_model():
    global _whisper_model
    if _whisper_model is None:
        try:
            import whisper

            logger.info(f"Loading Whisper model: {settings.WHISPER_MODEL}")
            _whisper_model = whisper.load_model(settings.WHISPER_MODEL)
        except ImportError:
            raise RuntimeError(
                "whisper package not installed. Run: pip install openai-whisper"
            )
    return _whisper_model


def _extract_audio(video_path: str) -> str:
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    result = subprocess.run(
        [
            "ffmpeg", "-y", "-i", video_path,
            "-vn", "-acodec", "pcm_s16le",
            "-ar", "16000", "-ac", "1",
            tmp.name,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio extraction failed: {result.stderr}")
    return tmp.name


def _transcribe_sync(video_path: str) -> dict[str, Any]:
    """CPU Whisper 转录（同步，供线程池调用）。"""
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")

    audio_path = None
    try:
        logger.info(f"Extracting audio from {video_path}")
        audio_path = _extract_audio(video_path)
        model = _load_model()
        logger.info("Whisper transcription started")
        result = model.transcribe(audio_path, language="zh", word_timestamps=False)
        segments = [
            {
                "start": float(s.get("start", 0)),
                "end": float(s.get("end", 0)),
                "text": (s.get("text") or "").strip(),
            }
            for s in (result.get("segments") or [])
            if (s.get("text") or "").strip()
        ]
        logger.info(f"Whisper done: {len(segments)} segments")
        return {
            "text": (result.get("text") or "").strip(),
            "segments": segments,
        }
    finally:
        if audio_path and os.path.exists(audio_path):
            os.unlink(audio_path)


async def transcribe_with_segments(video_path: str) -> dict[str, Any]:
    """
    返回：
    {
      "text": "完整 ASR 文本",
      "segments": [{"start": 0.0, "end": 2.5, "text": "..."}, ...]
    }
    """
    import asyncio

    if not settings.WHISPER_ENABLED:
        logger.info("Whisper disabled — returning mock transcript with segments")
        return _mock_result(video_path)

    # 本地 Whisper 在 CPU 上可能跑数分钟，放到线程避免卡住事件循环
    return await asyncio.to_thread(_transcribe_sync, video_path)


async def transcribe(video_path: str) -> str:
    """兼容旧接口：只返回完整文本。"""
    result = await transcribe_with_segments(video_path)
    return result["text"]


def _mock_result(video_path: str) -> dict[str, Any]:
    filename = Path(video_path).stem
    segments = [
        {"start": 0.0, "end": 3.2, "text": "大家好，我是恩瑞。"},
        {"start": 3.2, "end": 7.5, "text": "今天和大家聊一个很多人都会踩的坑——"},
        {"start": 7.5, "end": 12.0, "text": "为什么你用了 AI，效率反而降低了？"},
        {"start": 12.0, "end": 18.5, "text": "我在做 AI 应用开发时发现，大多数人把 AI 当成搜索引擎。"},
        {"start": 18.5, "end": 24.0, "text": "正确做法是：先找高频工作，拆步骤，再把 AI 嵌进流程。"},
        {"start": 24.0, "end": 29.5, "text": "这套方法我叫它 FDE：Flow、Data、Experience。"},
        {"start": 29.5, "end": 34.0, "text": "如果你也在做 AI 产品，评论区告诉我你的场景。"},
    ]
    text = "\n".join(s["text"] for s in segments)
    return {
        "text": f"【Mock 转录 — {filename}】\n{text}",
        "segments": segments,
    }
