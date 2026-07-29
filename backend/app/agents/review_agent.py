"""
Review Agent — 短视频内容质量评估（生产助手视角）

不判断「是否有多年经验 / 客户案例」。
重点检查：内容真实性、个人观点、明确价值、开头 Hook、信息密度。
"""
from __future__ import annotations

import json
import logging
import os
import random
import subprocess
from typing import Any

from app.config import profile_to_prompt_str
from app.schemas.video import VideoAnalysisResult
from app.services.llm_service import llm

logger = logging.getLogger(__name__)


def _ffprobe_info(file_path: str) -> dict[str, Any]:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", file_path],
            capture_output=True, text=True, timeout=15,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
    except Exception as e:
        logger.debug(f"ffprobe failed: {e}")
    return {}


def _get_duration(info: dict) -> float | None:
    try:
        return float(info.get("format", {}).get("duration", 0)) or None
    except Exception:
        return None


def _has_subtitle(info: dict) -> bool | None:
    streams = info.get("streams", [])
    if not streams:
        return None
    return any(s.get("codec_type") == "subtitle" for s in streams)


_SYSTEM_PROMPT = """你是 AI 短视频生产助手中的内容质检模块。

评估对象：AI应用开发者 / FDE实践者 的口播短视频。

【禁止】
- 不要要求或暗示用户应具备「多年行业经验」「服务过XX客户」「咨询专家身份」
- 不要因缺少客户案例而扣分

【必须检查】
1. 内容是否真实（有无虚构客户/年限/数据夸大）
2. 是否有个人观点（开发者视角、实践观察）
3. 是否有明确价值（可带走的方法/结论）
4. 开头 Hook（前 3 秒是否抓人）
5. 信息密度（是否空洞、是否一句一信息）

输出合法 JSON，不要其他文字。"""


def _build_review_prompt(
    duration: float | None,
    script_or_transcript: str,
    has_generated_subtitle: bool,
) -> str:
    return f"""
{profile_to_prompt_str()}

视频时长：{f'{duration:.1f}秒' if duration else '未知'}
是否已生成字幕文件：{'是' if has_generated_subtitle else '否'}

口播文案 / 校对文本：
{script_or_transcript or '（无）'}

请输出 JSON：
{{
  "score": 0-100,
  "hook_score": 0-100,
  "authenticity_score": 0-100,
  "viewpoint_score": 0-100,
  "value_score": 0-100,
  "info_density_score": 0-100,
  "problems": ["..."],
  "suggestions": ["..."],
  "info_density": "高/中/低",
  "publish_ready": true/false
}}
"""


def _mock_score(
    duration: float | None,
    has_subtitle: bool | None,
    text: str,
) -> VideoAnalysisResult:
    hook = round(random.uniform(60, 92), 1)
    authenticity = 88.0
    viewpoint = round(random.uniform(70, 93), 1)
    value = round(random.uniform(68, 90), 1)
    density = round(random.uniform(65, 90), 1)

    problems: list[str] = []
    suggestions: list[str] = []

    # 真实性风险词
    risk_terms = ["我服务过", "我的客户", "节省成本", "做了几年", "覆盖用户", "带领团队"]
    for term in risk_terms:
        if term in (text or ""):
            authenticity = 45.0
            problems.append(f"文案含可能虚构经历的表述：「{term}」")
            suggestions.append("改为「我最近开发了 / 我测试了 / 我观察到」等真实实践口吻")
            break

    if duration is not None:
        if duration < 15:
            problems.append("视频过短，观点可能展不开")
            suggestions.append("建议至少 30 秒，讲清一个完整观点")
        elif duration > 300:
            problems.append("时长偏长，完播压力大")
            suggestions.append("考虑拆成系列短视频")

    if has_subtitle is False:
        problems.append("尚未生成字幕文件")
        suggestions.append("跑一遍生产流程，生成 SRT/ASS 字幕")

    first_line = (text or "").strip().split("\n")[0][:40]
    if first_line and not any(x in first_line for x in ["？", "?", "！", "为什么", "别", "坑", "实测"]):
        if hook > 70:
            hook = 62.0
        problems.append("开头 Hook 偏弱，缺少冲突或疑问")
        suggestions.append("前 3 秒直接抛问题或反常识结论")

    if viewpoint < 75:
        problems.append("个人观点不够鲜明")
        suggestions.append("补一句「从开发者角度来看……」的明确立场")

    if value < 72:
        problems.append("可带走的价值不够明确")
        suggestions.append("结尾给出 1 个可执行方法或检查清单")

    if density < 70:
        problems.append("信息密度偏低，存在空话")
        suggestions.append("删掉套话，每 5 秒至少一个信息点")

    score = round(
        (hook + authenticity + viewpoint + value + density) / 5, 1
    )
    density_label = "高" if density >= 80 else ("中" if density >= 65 else "低")

    if not suggestions:
        suggestions.append("整体可用，检查字幕高亮词后即可发布")

    return VideoAnalysisResult(
        score=score,
        hook_score=hook,
        authenticity_score=authenticity,
        viewpoint_score=viewpoint,
        value_score=value,
        info_density_score=density,
        content_score=round((viewpoint + value) / 2, 1),
        expression_score=round((hook + density) / 2, 1),
        problems=problems,
        suggestions=suggestions,
        duration_seconds=duration,
        has_subtitle=has_subtitle,
        info_density=density_label,
        publish_ready=score >= 75 and authenticity >= 70,
        transcript_preview=(text[:300] if text else None),
    )


async def run_review_agent(
    file_path: str,
    transcript: str | None = None,
    original_script: str | None = None,
    has_generated_subtitle: bool = False,
) -> VideoAnalysisResult:
    """
    内容质检。优先用原始口播文案，其次用对齐/ASR 文本。
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Video file not found: {file_path}")

    info = _ffprobe_info(file_path)
    duration = _get_duration(info)
    embedded_sub = _has_subtitle(info)
    has_subtitle = True if has_generated_subtitle else embedded_sub

    text = (original_script or transcript or "").strip()

    if text and llm.provider != "mock" and llm.api_key:
        try:
            raw = await llm.chat_json(
                _SYSTEM_PROMPT,
                _build_review_prompt(duration, text, has_generated_subtitle),
            )
            if isinstance(raw, dict) and "score" in raw:
                authenticity = float(raw.get("authenticity_score", 80))
                viewpoint = float(raw.get("viewpoint_score", 75))
                value = float(raw.get("value_score", 75))
                density_score = float(raw.get("info_density_score", 70))
                return VideoAnalysisResult(
                    score=float(raw.get("score", 75)),
                    hook_score=float(raw.get("hook_score", 70)),
                    authenticity_score=authenticity,
                    viewpoint_score=viewpoint,
                    value_score=value,
                    info_density_score=density_score,
                    content_score=float(raw.get("content_score", (viewpoint + value) / 2)),
                    expression_score=float(raw.get("expression_score", 70)),
                    problems=raw.get("problems", []),
                    suggestions=raw.get("suggestions", []),
                    duration_seconds=duration,
                    has_subtitle=has_subtitle,
                    info_density=raw.get("info_density", "中"),
                    publish_ready=bool(raw.get("publish_ready", False)),
                    transcript_preview=text[:300] if text else None,
                )
        except Exception as e:
            logger.warning(f"LLM review failed: {e}, falling back to mock")

    return _mock_score(duration, has_subtitle, text)
