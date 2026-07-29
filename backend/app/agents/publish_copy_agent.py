"""
Publish Copy Agent — 根据选题 + 口播文案生成抖音 / 小红书发布文案

输出：各平台 title / content / tags，并附带后续数据复盘用的 match_key。
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from app.config import ACCOUNT_PROFILE, profile_to_prompt_str
from app.services.llm_service import llm

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """你是短视频多平台发布文案策划，服务真实个人账号：AI应用开发者 / FDE实践者 / AI创业实践者。

任务：根据【选题 + 口播文案 + Creator Profile】，分别生成适合「抖音」和「小红书」发布的标题、正文、标签。
必须紧扣视频真实内容，禁止脱离口播单独编造卖点。

════════════════════════════════════
共同规则
════════════════════════════════════
1. 像正在实践 AI 的人分享经验，不像培训机构广告
2. 禁止虚构客户、数据、年限、收益承诺
3. 标题要有传播点，但点进视频后内容必须能解释标题
4. 标签要可检索、与内容相关，不要堆无关热词
5. 抖音与小红书风格必须有差异，不要两套几乎一样

════════════════════════════════════
抖音（douyin）
════════════════════════════════════
- title：发布标题，≤30字，口语、冲突感或认知差，适合信息流点击
- content：简介/配文，≤100字，可含 2-4 个话题标签写法（#话题）
- tags：3-6 个话题词（不要带 #），偏短视频检索习惯

════════════════════════════════════
小红书（xiaohongshu）
════════════════════════════════════
- title：笔记标题，≤20字，更像「干货/避坑/亲测」分享感，可含数字或对比，但禁止虚构
- content：笔记正文，120-280字，分段清晰，可有小标题式换行，结尾轻度互动引导
- tags：5-8 个话题词（不要带 #），偏笔记搜索习惯

════════════════════════════════════
输出（只输出合法 JSON）
════════════════════════════════════
{
  "douyin": {
    "title": "...",
    "content": "...",
    "tags": ["...", "..."]
  },
  "xiaohongshu": {
    "title": "...",
    "content": "...",
    "tags": ["...", "..."]
  },
  "core_point": "本条内容的核心观点（一句话）"
}
"""


def _build_prompt(topic: str, script: str, cover_hint: str = "") -> str:
    script_excerpt = (script or "").strip()[:3500] or "（无口播文案，仅根据选题保守生成）"
    cover_block = f"\n【封面传播点参考】\n{cover_hint}\n" if cover_hint else ""
    return f"""
{profile_to_prompt_str()}

【选题】
{topic or '（无）'}
{cover_block}
【口播文案】
{script_excerpt}

请输出抖音 + 小红书两套发布文案 JSON。
"""


def _slug_key(platform: str, title: str) -> str:
    """后续可用标题匹配回流数据的稳定键。"""
    cleaned = re.sub(r"\s+", "", title or "")
    cleaned = re.sub(r"[#＠@]", "", cleaned)
    return f"{platform}:{cleaned[:40]}"


def _normalize_platform(raw: Any, platform: str, fallback_title: str) -> dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    title = str(data.get("title") or fallback_title or "AI实践分享").strip()
    content = str(data.get("content") or "").strip()
    tags_raw = data.get("tags") or []
    if isinstance(tags_raw, str):
        tags = [t.strip().lstrip("#") for t in re.split(r"[,，\s]+", tags_raw) if t.strip()]
    else:
        tags = [str(t).strip().lstrip("#") for t in tags_raw if str(t).strip()]

    # 长度约束
    if platform == "douyin":
        title = title[:30]
        content = content[:120]
        tags = tags[:6] or ["AI", "实践"]
    else:
        title = title[:20]
        content = content[:400]
        tags = tags[:8] or ["AI", "开发者", "实践笔记"]

    return {
        "title": title,
        "content": content,
        "tags": tags,
        # 复盘口子：后续可用 match_key / title 去平台侧对齐数据
        "match_key": _slug_key(platform, title),
        "platform": platform,
    }


def _fallback(topic: str, script: str) -> dict[str, Any]:
    name = ACCOUNT_PROFILE["name"]
    t = (topic or "AI实践分享").strip()
    snippet = re.sub(r"\s+", " ", (script or "").strip())[:80]
    core = snippet or f"关于{t}的实践观察"

    dy_title = t[:28] if len(t) <= 28 else t[:26] + "…"
    xhs_title = (t[:18] + "…") if len(t) > 18 else t

    return {
        "douyin": _normalize_platform(
            {
                "title": dy_title,
                "content": f"{core}\n我是{name}，持续分享AI落地实践。#AI #Agent #实践",
                "tags": ["AI", "Agent", "实践", "开发者"],
            },
            "douyin",
            t,
        ),
        "xiaohongshu": _normalize_platform(
            {
                "title": xhs_title,
                "content": (
                    f"【主题】{t}\n\n"
                    f"{core}\n\n"
                    f"记录一次真实实践观察，欢迎同行交流。\n"
                    f"— {name}"
                ),
                "tags": ["AI", "AI应用", "开发者笔记", "Agent", "实践"],
            },
            "xiaohongshu",
            t,
        ),
        "core_point": core[:120],
        "meta": {
            "topic": t,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "fallback",
        },
    }


def _normalize_result(raw: dict[str, Any], topic: str) -> dict[str, Any]:
    t = topic or "AI实践分享"
    douyin = _normalize_platform(raw.get("douyin"), "douyin", t)
    xhs = _normalize_platform(raw.get("xiaohongshu"), "xiaohongshu", t)
    core = str(raw.get("core_point") or "").strip()[:200]
    return {
        "douyin": douyin,
        "xiaohongshu": xhs,
        "core_point": core,
        "meta": {
            "topic": t,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "llm",
            # 后续数据分析可按 platforms / match_keys 索引
            "platforms": ["douyin", "xiaohongshu"],
            "match_keys": [douyin["match_key"], xhs["match_key"]],
        },
    }


async def run_publish_copy_agent(
    topic_title: str,
    script_preview: str = "",
    cover_hint: str = "",
) -> dict[str, Any]:
    """生成抖音 + 小红书发布文案（title/content/tags + 复盘 match_key）。"""
    topic = (topic_title or "").strip()
    script = (script_preview or "").strip()
    try:
        if llm.provider != "mock" and llm.api_key:
            raw = await llm.chat_json(
                _SYSTEM_PROMPT,
                _build_prompt(topic, script, cover_hint),
            )
            if isinstance(raw, dict) and (raw.get("douyin") or raw.get("xiaohongshu")):
                return _normalize_result(raw, topic)
    except Exception as e:
        logger.warning(f"Publish copy agent failed: {e}")

    return _fallback(topic, script)
