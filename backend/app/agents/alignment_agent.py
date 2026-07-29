"""
Script Alignment Agent — 字幕以「实际说的话」为准，口播文案仅作方言/同音校验。

原则：
1. 时间轴与节奏：严格沿用 ASR 分段的 start/end（与视频口型一致）
2. 字幕文字：以 ASR 听写结果为底稿（用户可能有约 5% 临场改口）
3. 口播文案用途：只修正方言、同音、近音导致的识别错字；不强制覆盖成文案原文
4. 若某句实际说的与文案明显不同，保留 ASR（以视频为准）
"""
from __future__ import annotations

import logging
import re
from typing import Any

from app.services.llm_service import llm

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """你是短视频字幕对齐专家。

目标：生成与视频「实际说的话」完全一致、节奏也一致的字幕。

════════════════════════════════════
角色分工（非常重要）
════════════════════════════════════
- 【ASR 分段】= 权威来源：决定「说了什么」和「什么时候说」
- 【原始口播文案】= 方言/同音校验词典：只用来修错字，不是要背下来的台词本

用户口播时约有 5% 内容可能临场改口，不完全照稿。
字幕必须跟视频一致，不能把没说的文案硬塞进字幕。

════════════════════════════════════
铁律
════════════════════════════════════
1. 时间戳：优先原样沿用每条 ASR 的 start/end，不要按文案字数重新均分时间
2. 文字：默认保留 ASR 内容；仅当能判断是同音/近音/方言误识别时，才改成文案里对应的正确用词
3. 若某段 ASR 与文案语义明显不同（临场发挥、少说、多说、换说法）→ 保留 ASR，不要改回文案
4. 不要编造视频里没出现的句子
5. 可合并过短片段或拆开过长片段以便阅读，但合并后的起止时间必须来自被合并 ASR 片段的首尾
6. 每条字幕建议 8–22 字，按自然口语断句
7. 只输出合法 JSON

输出格式：
{
  "aligned_text": "按实际口播校对后的完整文（与字幕一致）",
  "cues": [
    {"start": 0.0, "end": 2.5, "text": "与视频该时段说法一致的字幕"}
  ],
  "corrections": ["把 ASR「某某」按文案校正为「某某」（同音误识别）"]
}
"""


def _clean_asr_text(text: str) -> str:
    t = (text or "").strip()
    # Whisper 常见噪声标记
    t = re.sub(r"\[.*?\]|\(.*?\)", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _merge_short_cues(
    cues: list[dict[str, Any]], *, min_chars: int = 4, max_chars: int = 22
) -> list[dict[str, Any]]:
    """合并过短字幕，保持时间轴连续，不重算比例。"""
    if not cues:
        return []
    merged: list[dict[str, Any]] = []
    buf = dict(cues[0])
    for cue in cues[1:]:
        buf_text = buf["text"]
        next_text = cue["text"]
        combined = f"{buf_text}{next_text}"
        # 同句粘连且不太长则合并
        gap = float(cue["start"]) - float(buf["end"])
        if len(buf_text) < min_chars or (gap < 0.35 and len(combined) <= max_chars):
            buf["end"] = cue["end"]
            buf["text"] = combined
        else:
            merged.append(buf)
            buf = dict(cue)
    merged.append(buf)
    return merged


def _split_long_cue(cue: dict[str, Any], max_chars: int = 22) -> list[dict[str, Any]]:
    """过长字幕按标点/长度拆开，时间按字符比例切（仅拆这一条，不跨句重排）。"""
    text = cue["text"]
    if len(text) <= max_chars:
        return [cue]

    parts = re.split(r"(?<=[，,。！？!?；;、])", text)
    parts = [p for p in parts if p.strip()]
    if len(parts) <= 1:
        # 无标点：硬切
        parts = []
        for i in range(0, len(text), max_chars):
            parts.append(text[i : i + max_chars])

    # 再合并过碎片段
    chunks: list[str] = []
    buf = ""
    for p in parts:
        if buf and len(buf) + len(p) > max_chars:
            chunks.append(buf)
            buf = p
        else:
            buf += p
    if buf:
        chunks.append(buf)

    start = float(cue["start"])
    end = float(cue["end"])
    dur = max(end - start, 0.05)
    total = sum(max(len(c), 1) for c in chunks)
    out: list[dict[str, Any]] = []
    cursor = start
    for i, chunk in enumerate(chunks):
        seg = dur * (len(chunk) / total)
        seg_end = end if i == len(chunks) - 1 else cursor + seg
        out.append({
            "start": round(cursor, 2),
            "end": round(seg_end, 2),
            "text": chunk.strip(),
        })
        cursor = seg_end
    return out


def _refine_cues(cues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cues = _merge_short_cues(cues)
    refined: list[dict[str, Any]] = []
    for c in cues:
        refined.extend(_split_long_cue(c))
    # 保证 end > start
    for c in refined:
        if c["end"] <= c["start"]:
            c["end"] = round(c["start"] + 0.4, 2)
    return refined


def _align_heuristic(
    original_script: str, asr_segments: list[dict[str, Any]]
) -> dict[str, Any]:
    """
    启发式：字幕文字与时间均来自 ASR；口播文案不覆盖时间轴。
    （无 LLM 时无法精细纠同音，只做清洗与断句）
    """
    if not asr_segments:
        sentences = [
            p.strip()
            for p in re.split(r"(?<=[。！？!?；;\n])", original_script)
            if p.strip()
        ]
        cues = []
        t = 0.0
        for sent in sentences:
            cues.append({"start": t, "end": t + 3.0, "text": sent})
            t += 3.0
        return {
            "aligned_text": original_script.strip() or "",
            "cues": cues,
            "corrections": ["无 ASR 分段，暂用口播文案等间隔（无法对齐真实口型）"],
        }

    cues = []
    for s in asr_segments:
        text = _clean_asr_text(str(s.get("text") or ""))
        if not text:
            continue
        cues.append({
            "start": float(s.get("start", 0)),
            "end": float(s.get("end", 0)),
            "text": text,
        })

    cues = _refine_cues(cues)
    aligned = "".join(c["text"] for c in cues)
    corrections = ["以 ASR 实际口播为字幕基准，保留原始时间戳"]
    if original_script.strip():
        corrections.append("口播文案仅作参考；无 LLM 时未做同音纠错")

    return {
        "aligned_text": aligned,
        "cues": cues,
        "corrections": corrections,
    }


def _normalize_llm_cues(
    raw_cues: list[Any],
    asr_segments: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """校验 LLM 输出：时间落在 ASR 范围内，过滤空句。"""
    if not asr_segments:
        asr_start, asr_end = 0.0, 9999.0
    else:
        asr_start = float(asr_segments[0].get("start", 0))
        asr_end = float(asr_segments[-1].get("end", asr_start + 1))

    cues: list[dict[str, Any]] = []
    for c in raw_cues:
        if not isinstance(c, dict):
            continue
        text = _clean_asr_text(str(c.get("text") or ""))
        if not text:
            continue
        start = float(c.get("start", 0))
        end = float(c.get("end", start + 0.5))
        # 轻度钳制，防止 LLM 漂到视频外
        start = max(asr_start - 0.5, min(start, asr_end))
        end = max(start + 0.2, min(end, asr_end + 0.5))
        cues.append({"start": round(start, 2), "end": round(end, 2), "text": text})
    return _refine_cues(cues)


async def run_alignment_agent(
    original_script: str | None,
    asr_segments: list[dict[str, Any]] | None = None,
    asr_text: str | None = None,
) -> dict[str, Any]:
    """
    对齐策略：ASR 定内容与节奏；口播文案只纠方言/同音错字。

    Returns:
        aligned_text, cues[{start,end,text}], corrections[]
    """
    script = (original_script or "").strip()
    segments = asr_segments or []

    if segments and llm.provider != "mock" and llm.api_key:
        try:
            user = f"""
【ASR 分段时间戳】（权威：实际说了什么 + 何时说）
{segments}

【ASR 完整文本】
{asr_text or ''}

【原始口播文案】（仅作方言/同音校验词典，不要强制覆盖成文案）
{script or '（未提供）'}

请生成与视频实际口播一致的字幕 JSON。
记住：改口、少说、多说处以 ASR 为准；只修明显同音错字。
"""
            raw = await llm.chat_json(_SYSTEM_PROMPT, user)
            if isinstance(raw, dict) and raw.get("cues"):
                cues = _normalize_llm_cues(raw["cues"], segments)
                if cues:
                    aligned = (raw.get("aligned_text") or "").strip()
                    if not aligned:
                        aligned = "".join(c["text"] for c in cues)
                    return {
                        "aligned_text": aligned,
                        "cues": cues,
                        "corrections": raw.get("corrections") or [
                            "已按 ASR 节奏对齐，口播文案仅用于纠错"
                        ],
                    }
        except Exception as e:
            logger.warning(f"LLM alignment failed: {e}, falling back to ASR heuristic")

    return _align_heuristic(script, segments)
