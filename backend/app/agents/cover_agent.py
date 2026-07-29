"""
Cover Agent — 根据选题 + 口播文案 + Creator Profile 生成短视频封面方案

封面图片由 cover_image_service 基于模板叠加文案生成；
本 Agent 负责提炼传播点、封面文字与动态 image_prompt。
"""
from __future__ import annotations

import logging
import re
from typing import Any

from app.config import ACCOUNT_PROFILE, profile_to_prompt_str
from app.services.llm_service import llm

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """你是短视频封面策划，服务真实个人账号：AI应用开发者 / FDE实践者 / AI创业实践者。

你的目标：根据【选题 + 口播文案 + Creator Profile】生成适合短视频发布的封面。
封面必须准确反映视频核心观点，同时提升点击率；禁止脱离内容单独生成。

════════════════════════════════════
第一步：先分析，再生成（内部完成，写入分析字段）
════════════════════════════════════
必须先回答：
1. 这条视频解决什么问题？
2. 用户为什么值得点击？
3. 视频里最有价值的一句话是什么？
4. 哪个观点最适合作为封面传播点？

把结论写入：
- extracted_core_point：从口播提炼的核心观点（不是选题复述）
- click_reason：用户会点击的真实理由（基于内容价值，不靠夸张）

════════════════════════════════════
第二步：封面文字策略（自动选择，不要套固定模板）
════════════════════════════════════
封面文字不是简单复制选题。

禁止：
- 直接照搬视频标题 / 选题原文
- 技术名词堆叠（如「RAG+Agent+多模态架构解析」）
- 直接用文案第一句话
- 培训机构广告口吻、贩卖焦虑、承诺收益

应该：从口播内容提炼最有传播性的表达。
根据本条内容气质，自动选择最合适的一种（可组合，但不要每条都用同一招）：
- 提出问题
- 制造认知差
- 提炼观点
- 突出结果
- 放大用户痛点

口吻要求：像一个正在实践 AI 的人分享经验，不像 AI 培训机构广告。

════════════════════════════════════
内容一致性与真实性
════════════════════════════════════
1. 封面必须与视频高度相关：用户点进去后，视频内容必须能解释封面
2. 不夸大：禁止文案未提及的效果、虚构数据、虚构案例、夸大收益
3. 严格遵循账号画像的禁止事项；不虚构身份与经历
4. 适配多种内容类型：AI Agent / RAG / FDE / AI产品 / 技术教程 / 创业观察 / 行业分析

════════════════════════════════════
封面图片 Prompt（image_prompt）
════════════════════════════════════
必须根据选题、文案主题、视频情绪动态生成英文视觉描述，服务于内容点击。

禁止默认套用：科技蓝背景、机器人、代码屏幕瀑布、赛博霓虹。

按内容气质选择视觉方向，例如：
- 技术分析 → 开发场景、产品界面、工作台、架构示意氛围
- 创业观点 → 人物思考、办公场景、决策瞬间
- 工具体验 → 产品/工具展示、使用瞬间
- 问题讨论 → 对比、冲突、前后反差视觉
- 教程拆解 → 清晰步骤感、白板/笔记/界面聚焦

image_prompt 要求：
- 英文，具体、可执行，适合竖版 9:16 短视频封面
- 留出上部或主视觉旁的文字安全区（不要写具体中文文字进画面）
- 明确写：Absolutely NO text, letters, numbers, watermark, logo
- 风格贴近真实创作者内容封面，避免廉价 AI 模板感

════════════════════════════════════
输出格式（只输出合法 JSON，不要其他文字）
════════════════════════════════════
{
  "extracted_core_point": "从口播提炼的核心观点",
  "click_reason": "用户为什么会点击",
  "title": "视频发布标题，≤20字，可基于选题优化但须忠于内容",
  "cover_title": "封面主文案，3-10字，大字展示，传播性强",
  "cover_text": "与 cover_title 相同（兼容旧字段）",
  "cover_subtitle": "封面副文案，≤12字，可空；补充主文案而非重复",
  "description": "视频简介，≤100字，含话题标签",
  "image_prompt": "英文封面视觉描述"
}
"""


def _build_prompt(topic: str, script: str) -> str:
    script_body = (script or "").strip()
    # 给足口播上下文，便于提炼核心观点与冲突点
    script_excerpt = script_body[:3500] if script_body else "（无口播文案，仅根据选题推理；封面须保守，避免夸大）"
    return f"""
{profile_to_prompt_str()}

【选题 / 视频主题】
{topic}

请据此理解：视频主题、用户关注点、内容方向。

【口播文案】
{script_excerpt}

请据此提取：核心观点、最大冲突点、用户痛点、关键价值、视频真正想表达的内容。

请先完成内部分析，再生成一套封面方案 JSON。
务必让封面文字来自口播传播点，而不是复述选题。
"""


def _normalize_result(raw: dict[str, Any], topic: str) -> dict[str, Any]:
    """统一字段，兼容 title/cover_text 与 cover_title。"""
    cover_main = (
        str(raw.get("cover_title") or raw.get("cover_text") or "").strip()
        or (topic[:8] if topic else "AI实践")
    )
    title = str(raw.get("title") or topic or cover_main).strip()
    subtitle = str(raw.get("cover_subtitle") or "").strip()
    description = str(raw.get("description") or "").strip()
    image_prompt = str(raw.get("image_prompt") or "").strip()
    core = str(raw.get("extracted_core_point") or "").strip()
    click = str(raw.get("click_reason") or "").strip()

    if not image_prompt:
        image_prompt = _fallback_image_prompt(topic, core)

    return {
        # 兼容现有消费方（video_service / CoverSuggestion）
        "title": title[:30],
        "cover_text": cover_main[:12],
        "cover_subtitle": subtitle[:16],
        "description": description[:200],
        "image_prompt": image_prompt[:1200],
        # 用户约定字段
        "cover_title": cover_main[:12],
        # 内部分析字段
        "extracted_core_point": core[:200],
        "click_reason": click[:200],
    }


def _fallback_image_prompt(topic: str, core_point: str = "") -> str:
    """无 LLM image_prompt 时的轻量兜底：按主题词粗分视觉方向，避免固定科技模板。"""
    text = f"{topic} {core_point}".lower()
    if any(k in text for k in ("创业", "商业", "融资", "产品经理", "决策", "观察")):
        scene = (
            "thoughtful young East Asian creator at a simple desk, soft daylight, "
            "notebook and laptop closed, contemplative startup atmosphere"
        )
    elif any(k in text for k in ("工具", "体验", "测评", "上手", "产品", "界面")):
        scene = (
            "clean product demo scene, laptop screen showing a minimal app UI mock, "
            "hands interacting, practical maker vibe"
        )
    elif any(k in text for k in ("问题", "坑", "失败", "为什么", "冲突", "误区")):
        scene = (
            "visual tension of two paths: messy sticky notes vs clear checklist on desk, "
            "problem-discussion mood, high contrast but realistic"
        )
    elif any(k in text for k in ("教程", "拆解", "怎么做", "步骤", "实现", "rag", "agent", "fde")):
        scene = (
            "developer workspace with focused coding session, subtle UI diagrams on secondary monitor, "
            "practical technical breakdown atmosphere, not sci-fi"
        )
    else:
        scene = (
            "authentic AI practitioner sharing experience: young East Asian creator, "
            "natural indoor light, calm professional workspace, human and grounded"
        )

    return (
        f"Vertical 9:16 Douyin short-video cover illustration. {scene}. "
        "Upper area kept relatively clear as safe space for later Chinese title overlay. "
        "High contrast, premium thumbnail, realistic creator aesthetic. "
        "Absolutely NO text, NO letters, NO numbers, NO watermark, NO logo."
    )


def _fallback_copy(topic: str, script: str = "") -> dict[str, str]:
    """Mock / LLM 失败时的保守兜底：尽量从口播取短句，避免直接堆技术词。"""
    t = (topic or "AI实践").strip()
    name = ACCOUNT_PROFILE["name"]

    cover_main = ""
    core = ""
    if script:
        # 优先取口播中的问句或短观点句
        for m in re.finditer(r"[^。！？\n]{4,18}[？?]", script):
            cover_main = m.group(0).strip()
            break
        if not cover_main:
            for m in re.finditer(r"[^。！？\n]{6,16}[。！]", script):
                candidate = m.group(0).strip().rstrip("。！")
                if candidate and candidate not in t:
                    cover_main = candidate
                    break
        # 核心观点：取第一句较完整的陈述
        for m in re.finditer(r"[^。！？\n]{8,40}[。！]", script):
            core = m.group(0).strip()
            break

    if not cover_main:
        short = re.sub(r"[，。！？、\s]", "", t)[:8] or "AI实践"
        cover_main = short

    cover_main = cover_main[:10]
    core = core or f"围绕「{t}」的实践观点"
    click = "封面点出内容里的关键冲突或结论，点进去能听到完整解释"

    return _normalize_result(
        {
            "title": t[:20],
            "cover_title": cover_main,
            "cover_text": cover_main,
            "cover_subtitle": "实践分享",
            "description": f"关于{t}的实践分享。{name}。#AI #Agent #实践",
            "extracted_core_point": core,
            "click_reason": click,
            "image_prompt": _fallback_image_prompt(t, core),
        },
        t,
    )


async def extract_cover_copy(topic_title: str, script_preview: str = "") -> dict[str, Any]:
    """根据选题 + 口播生成单套封面文案与 image_prompt。"""
    topic = (topic_title or "").strip()
    script = (script_preview or "").strip()
    try:
        if llm.provider != "mock" and llm.api_key:
            raw = await llm.chat_json(_SYSTEM_PROMPT, _build_prompt(topic, script))
            if isinstance(raw, dict) and (raw.get("cover_title") or raw.get("cover_text")):
                return _normalize_result(raw, topic)
    except Exception as e:
        logger.warning(f"Cover copy extraction failed: {e}")

    return _fallback_copy(topic, script)


async def run_cover_agent(
    topic_title: str,
    script_preview: str = "",
    video_summary: str = "",
) -> dict[str, Any]:
    """兼容旧调用：返回单套封面方案（含分析字段与 image_prompt）。"""
    script = script_preview or ""
    if video_summary and video_summary not in script:
        script = f"{script}\n\n【视频摘要】\n{video_summary}".strip()
    return await extract_cover_copy(topic_title, script)
