"""
Subtitle Agent — 生成 SRT / ASS 字幕，支持关键词高亮。
"""
from __future__ import annotations

import logging
import re
from typing import Any

from app.services.llm_service import llm

logger = logging.getLogger(__name__)

# 默认高亮词（AI 实践向）
_DEFAULT_KEYWORDS = [
    "Agent", "RAG", "FDE", "AI", "工作流", "落地", "实践",
    "知识库", "独立开发", "工具调用", "流程",
]


def _format_srt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms >= 1000:
        ms = 0
        s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _format_ass_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 0
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def cues_to_srt(cues: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for i, cue in enumerate(cues, 1):
        start = _format_srt_time(float(cue["start"]))
        end = _format_srt_time(float(cue["end"]))
        text = (cue.get("text") or "").strip()
        lines.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines).strip() + "\n"


def _highlight_ass_text(text: str, keywords: list[str]) -> str:
    """把关键词包上 ASS 颜色标签（黄色高亮）。"""
    if not keywords:
        return text
    # 长词优先，避免短词抢先匹配
    ordered = sorted(set(keywords), key=len, reverse=True)
    result = text
    for kw in ordered:
        if not kw:
            continue
        pattern = re.compile(re.escape(kw), re.IGNORECASE)
        result = pattern.sub(
            lambda m: r"{\c&H00FFFF&}" + m.group(0) + r"{\c&HFFFFFF&}",
            result,
        )
    return result


def cues_to_ass(cues: list[dict[str, Any]], keywords: list[str] | None = None) -> str:
    keywords = keywords or []
    header = """[Script Info]
Title: AI Content Agent Subtitles
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Unicode MS,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,280,1
Style: Highlight,Arial Unicode MS,64,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,280,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for cue in cues:
        start = _format_ass_time(float(cue["start"]))
        end = _format_ass_time(float(cue["end"]))
        text = _highlight_ass_text((cue.get("text") or "").strip(), keywords)
        events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")
    return header + "\n".join(events) + "\n"


async def extract_keywords(
    script: str, extra: list[str] | None = None
) -> list[str]:
    """从文案提取适合高亮的关键词。"""
    found = [kw for kw in _DEFAULT_KEYWORDS if kw.lower() in script.lower()]
    if extra:
        found.extend(extra)

    if llm.provider != "mock" and llm.api_key and script.strip():
        try:
            raw = await llm.chat_json(
                "从短视频口播文案中提取 3-8 个适合字幕高亮的关键词。"
                "输出 JSON：{\"keywords\":[\"...\"]}",
                f"文案：\n{script[:1500]}",
            )
            if isinstance(raw, dict):
                for k in raw.get("keywords") or []:
                    if isinstance(k, str) and k.strip():
                        found.append(k.strip())
        except Exception as e:
            logger.warning(f"Keyword extraction failed: {e}")

    # 去重保序
    seen: set[str] = set()
    result: list[str] = []
    for k in found:
        key = k.lower()
        if key not in seen:
            seen.add(key)
            result.append(k)
    return result[:12]


async def run_subtitle_agent(
    cues: list[dict[str, Any]],
    script: str = "",
    keywords: list[str] | None = None,
) -> dict[str, Any]:
    """
    生成 SRT / ASS 字幕。

    Returns:
        srt, ass, keywords, cues(带 highlight 标记)
    """
    kws = keywords or await extract_keywords(script)
    enriched = []
    for i, cue in enumerate(cues):
        text = (cue.get("text") or "").strip()
        highlight = any(kw.lower() in text.lower() for kw in kws)
        enriched.append({
            "index": i + 1,
            "start": float(cue.get("start", 0)),
            "end": float(cue.get("end", 0)),
            "text": text,
            "highlight": highlight,
        })

    return {
        "srt": cues_to_srt(enriched),
        "ass": cues_to_ass(enriched, kws),
        "keywords": kws,
        "cues": enriched,
    }
