"""
Topic Validator — 选题内容真实性校验

检测可能虚构经历、客户案例或商业数据的表述，标记 needs_review。
"""
from __future__ import annotations

import re
from typing import Any

# 可能暗示虚构经历的表述模式
_RISK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("服务客户", re.compile(r"我服务过|服务过.{0,6}(企业|公司|客户)")),
    ("客户归属", re.compile(r"我的客户|客户.{0,4}(公司|企业)")),
    ("帮助客户", re.compile(r"帮助.{0,8}(客户|企业|公司)|帮.{0,4}(客户|企业).{0,6}(节省|实现|落地)")),
    ("销售广告", re.compile(r"帮助\d+家.{0,6}(公司|企业).{0,6}(转型|落地|实现)|实现AI转型")),
    ("多年经验", re.compile(r"(做|从事|深耕).{0,6}(AI|企业|咨询|落地).{0,4}\d+年|多年.{0,4}经验")),
    ("节省成本", re.compile(r"节省.{0,6}(成本|费用|开支)|降本.{0,4}\d+")),
    ("覆盖用户", re.compile(r"覆盖.{0,6}(用户|客户)|.{0,4}万.{0,2}用户")),
    ("公司采用", re.compile(r"(公司|企业|客户).{0,6}(采用|使用|部署).{0,6}(我的|我们)")),
    ("团队规模", re.compile(r"我带领.{0,6}团队|带领.{0,4}\d+人")),
    ("咨询专家口吻", re.compile(r"咨询专家|行业专家|资深顾问")),
]

# 需要检查的字段
_CHECK_FIELDS = (
    "title",
    "hook",
    "why_me",
    "target_audience",
    "reason",
    "business_value",
    "recommended_angle",
    "why_stop",
    "story_angle",
    "risk_check",
)


def validate_topic_authenticity(topic: dict[str, Any]) -> dict[str, Any]:
    """
    校验选题文本真实性，返回带 needs_review 和 risk_check 的副本。

    needs_review=True 表示检测到可能虚构经历的表述，需人工审核。
    """
    result = dict(topic)
    matched: list[str] = []

    for field in _CHECK_FIELDS:
        text = result.get(field)
        if not text or not isinstance(text, str):
            continue
        for label, pattern in _RISK_PATTERNS:
            if pattern.search(text):
                matched.append(f"{field}：{label}（「{text[:40]}…」）" if len(text) > 40 else f"{field}：{label}（「{text}」）")

    if matched:
        result["needs_review"] = True
        existing = (result.get("risk_check") or "").strip()
        risk_detail = "；".join(dict.fromkeys(matched))  # 去重保序
        result["risk_check"] = f"{existing}；{risk_detail}".strip("；") if existing else risk_detail
    else:
        result.setdefault("needs_review", False)
        if not result.get("risk_check"):
            result["risk_check"] = "通过真实性校验"

    return result


def validate_topics(topics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """批量校验选题列表。"""
    return [validate_topic_authenticity(t) for t in topics]
