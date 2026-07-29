"""
Topic Agent — 选题生成

定位：AI应用开发者，用实践帮助「普通用户 / 开发者 / 企业老板」理解、使用、落地AI。
内容比例约：普通用户 40% / 开发者 30% / 企业老板 30%。
"""
from __future__ import annotations

import logging
import random
from typing import Any

from app.config import profile_to_prompt_str, ACCOUNT_PROFILE
from app.schemas.topic import TopicCreate
from app.services.llm_service import llm
from app.agents.topic_validator import validate_topic_authenticity

logger = logging.getLogger(__name__)

# ── System Prompt ────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """你是一位专业的短视频选题策划师，服务对象是 AI应用开发者 / FDE实践者 个人品牌账号。

【铁律 — 不可违反】
1. 这是真实个人账号，禁止编造主理人的经历、客户、年限、用户数、节省成本等数据
2. 身份是 AI应用开发者 / FDE实践者 / AI创业实践者，不是 AI咨询专家
3. 内容像「实践者在分享观察与方法」，不像「咨询顾问在卖方案」
4. 严格遵循账号画像中的【禁止事项】和【禁止表述】
5. 技术能力只能引用画像中的【背景能力】，不得编造额外履历
6. 「普通大众」= 想用AI改善工作与生活的职场/生活用户，绝不是泛娱乐流量用户

【账号定位】
一个AI应用开发者，用实践和案例帮助不同人群：理解AI、使用AI、落地AI。
不是：AI新闻号 / 纯技术教程号 / AI咨询公司宣传号。

【目标用户与内容比例（必须遵守）】
1. 普通用户（约40%）：非技术人员；认识AI、学会工具、提升效率、解决日常问题
   - 少术语，用生活/工作场景解释
   - 禁止：模型参数、代码实现、架构设计、过度技术化
2. 开发者（约30%）：Agent / RAG / AI Coding / FDE / 应用架构；可深入技术
3. 企业老板（约30%）：业务场景、落地方法、常见误区、项目价值判断
   - 禁止销售广告：「帮助100家公司实现AI转型」
   - 应写观察：「很多企业做AI时容易忽略的一个问题」

【内容目的（每个选题必须标注一个）】
- 流量：帮助更多人理解AI（多用于普通用户）
- 信任：展示技术能力（多用于开发者）
- 转化：展示企业AI解决思路（多用于企业老板）

【选题类型优先级】
① 场景实践型（普通人能立刻用 / 自己测过的工具与方法）
② 个人开发实践型（Agent、RAG、AI产品）
③ 技术拆解型（给开发者）
④ 企业AI观察型（业务问题与误区，不卖方案）
⑤ 行业趋势型（最低优先级，必须有实践观点）

【标题风格】
✗ 错误：《我做企业AI落地4年，告诉你Agent为什么失败》
✗ 错误：《帮助100家公司实现AI转型的秘密》
✗ 错误：纯娱乐标题、无AI价值的猎奇标题
✓ 正确：《普通人如何开始用AI提高效率》
✓ 正确：《我测试了多个Agent项目后，发现企业真正需要的是什么》
✓ 正确：《很多企业做AI时容易忽略的一个问题》

【每个选题必须回答】
- audience_segment：普通用户 / 开发者 / 企业老板（三选一）
- content_purpose：流量 / 信任 / 转化（三选一）
- target_audience：具体受众说明（含分层标签）
- why_me：为什么适合恩瑞讲（基于画像背景能力）
- risk_check：真实性自检（无风险写「无虚构风险」）

【输出格式】
合法 JSON 数组，不包含任何其他文字或代码围栏"""


def _build_user_prompt(count: int, keywords: list[str] | None) -> str:
    kw = f"\n额外关键词提示：{', '.join(keywords)}" if keywords else ""
    directions = "、".join(ACCOUNT_PROFILE["content_direction"])
    # 按比例提示本次批次应覆盖的人群分布
    n_mass = max(1, round(count * 0.4))
    n_dev = max(1, round(count * 0.3))
    n_biz = max(1, count - n_mass - n_dev)
    return f"""
【账号品牌画像】
{profile_to_prompt_str()}
{kw}

请基于以上品牌定位，生成 {count} 个短视频选题。
优先覆盖内容方向：{directions}

【本次人群配比建议】
- 普通用户约 {n_mass} 条
- 开发者约 {n_dev} 条
- 企业老板约 {n_biz} 条

要求：
- 每条必须先判断目标人群与内容目的，再写标题
- 标题有观点、通俗或有实践张力；禁止编造数字、客户、年限、业绩
- 普通用户选题必须通俗易懂，用场景说话
- 企业选题写业务观察与误区，不要销售广告
- 像实践者分享，不要咨询专家或行业领袖口吻
- why_me 必须基于背景能力，非虚构履历

每个选题必须包含以下字段：
- title：选题标题
- hook：开头钩子
- why_me：为什么适合恩瑞讲
- audience_segment：普通用户 / 开发者 / 企业老板
- content_purpose：流量 / 信任 / 转化
- target_audience：目标受众（格式如「普通用户｜职场人士、学生」）
- personal_fit_score：人设契合度（0-100 数字）
- business_value_score：商业价值评分（0-100 数字）
- risk_check：真实性自检说明

直接输出 JSON 数组：[{{"title":"...","hook":"...","why_me":"...","audience_segment":"普通用户","content_purpose":"流量","target_audience":"普通用户｜职场人士","personal_fit_score":85,"business_value_score":80,"risk_check":"无虚构风险"}}]
"""


# ── Mock 数据池（无真实 LLM 时的兜底，约 40/30/30）──────────────────────────

_MOCK_POOL: list[dict[str, Any]] = [
    # 普通用户 ~40%
    {
        "title": "普通人如何开始使用AI提高效率",
        "hook": "不会写代码，也能把重复工作交给AI——从哪一步开始？",
        "why_me": "有独立开发与日常用AI提效实践，能把方法讲成普通人能跟着做的步骤",
        "audience_segment": "普通用户",
        "content_purpose": "流量",
        "target_audience": "普通用户｜职场人士、学生、想学AI工具的人",
        "personal_fit_score": 90.0,
        "business_value_score": 86.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "3个每天都能用上的AI工具",
        "hook": "不是追新，是真正每天打开就会省时间的三个用法",
        "why_me": "自己在工作和内容生产里高频使用AI工具，能分享可复用场景",
        "audience_segment": "普通用户",
        "content_purpose": "流量",
        "target_audience": "普通用户｜职场人士、自由职业者",
        "personal_fit_score": 88.0,
        "business_value_score": 84.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "不会写代码的人，怎么用AI处理重复工作",
        "hook": "复制粘贴、整理表格、写初稿——这些最耗人，AI其实最擅长",
        "why_me": "能从应用视角解释「什么适合交给AI」，而不是教人写代码",
        "audience_segment": "普通用户",
        "content_purpose": "流量",
        "target_audience": "普通用户｜职场人士、学生",
        "personal_fit_score": 89.0,
        "business_value_score": 85.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "AI时代，普通人真正该补的不是提示词技巧",
        "hook": "很多人在背提示词，却还是没把AI嵌进自己的工作流",
        "why_me": "有AI应用与工作流实践，能讲清「会用工具」和「真提效」的差别",
        "audience_segment": "普通用户",
        "content_purpose": "流量",
        "target_audience": "普通用户｜职场人士、想提升效率的人",
        "personal_fit_score": 91.0,
        "business_value_score": 82.0,
        "risk_check": "无虚构风险",
    },
    # 开发者 ~30%
    {
        "title": "我测试了多个 RAG 方案后，发现检索准不准不是第一优先级",
        "hook": "向量库选对了，业务方还是不满意——问题出在哪？",
        "why_me": "有 RAG 知识库实践，能从开发者角度拆解「能检索」和「能回答问题」的差距",
        "audience_segment": "开发者",
        "content_purpose": "信任",
        "target_audience": "开发者｜做知识库的程序员、AI开发者",
        "personal_fit_score": 94.0,
        "business_value_score": 82.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "FDE 实践：把 Agent 嵌进流程，而不是多做一个聊天入口",
        "hook": "很多 AI 项目失败，不是模型不行，是流程没改",
        "why_me": "定位是 FDE 实践者，能把「流程嵌入」讲成可执行的开发视角",
        "audience_segment": "开发者",
        "content_purpose": "信任",
        "target_audience": "开发者｜AI开发者、后端工程师",
        "personal_fit_score": 96.0,
        "business_value_score": 85.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "我最近在做一个 Agent 项目，工具调用失败比想象中更常见",
        "hook": "模型回答对了，工具没调起来——这类问题怎么兜底？",
        "why_me": "有 Agent 项目开发实践，能分享真实的工程踩坑",
        "audience_segment": "开发者",
        "content_purpose": "信任",
        "target_audience": "开发者｜AI开发者、后端工程师",
        "personal_fit_score": 92.0,
        "business_value_score": 76.0,
        "risk_check": "无虚构风险",
    },
    # 企业老板 ~30%
    {
        "title": "很多企业做AI时容易忽略的一个问题",
        "hook": "不是模型不够强，是没有先想清楚要解决哪一个业务环节",
        "why_me": "有企业AI应用观察与开发实践，能从落地视角讲常见误区，不卖方案",
        "audience_segment": "企业老板",
        "content_purpose": "转化",
        "target_audience": "企业老板｜企业负责人、创业者",
        "personal_fit_score": 93.0,
        "business_value_score": 88.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "企业想上 Agent，我先看任务能不能拆，而不是先选模型",
        "hook": "Agent 落地的第一关，不是 Prompt，是任务拆解",
        "why_me": "有 Agent 项目实践，能从开发者视角讲可控性与边界设计",
        "audience_segment": "企业老板",
        "content_purpose": "转化",
        "target_audience": "企业老板｜企业负责人、创业者",
        "personal_fit_score": 91.0,
        "business_value_score": 83.0,
        "risk_check": "无虚构风险",
    },
    {
        "title": "如何判断一个AI项目值不值得做",
        "hook": "先问三件事：谁用、多频、结果能不能验收",
        "why_me": "做过AI应用与产品实践，能把「项目价值判断」讲成可执行清单",
        "audience_segment": "企业老板",
        "content_purpose": "转化",
        "target_audience": "企业老板｜创业者、业务决策者",
        "personal_fit_score": 90.0,
        "business_value_score": 87.0,
        "risk_check": "无虚构风险",
    },
]


# ── Agent entry point ─────────────────────────────────────────────────────────

_VALID_SEGMENTS = {"普通用户", "开发者", "企业老板"}
_VALID_PURPOSES = {"流量", "信任", "转化"}


def _normalize_audience_fields(d: dict[str, Any]) -> dict[str, Any]:
    """统一人群分层与内容目的，写入现有字段，兼容前端展示。"""
    item = dict(d)
    segment = str(item.get("audience_segment") or "").strip()
    purpose = str(item.get("content_purpose") or "").strip()

    # 从 target_audience 兜底推断分层
    ta = str(item.get("target_audience") or "")
    if segment not in _VALID_SEGMENTS:
        if any(k in ta for k in ("普通", "职场", "学生", "大众")):
            segment = "普通用户"
        elif any(k in ta for k in ("开发", "程序", "工程", "技术")):
            segment = "开发者"
        elif any(k in ta for k in ("企业", "老板", "创业", "负责")):
            segment = "企业老板"
        else:
            segment = "普通用户"

    if purpose not in _VALID_PURPOSES:
        purpose = {
            "普通用户": "流量",
            "开发者": "信任",
            "企业老板": "转化",
        }[segment]

    item["audience_segment"] = segment
    item["content_purpose"] = purpose

    # target_audience：保证带分层前缀，便于列表一眼识别
    if not ta.startswith(segment):
        detail = ta or {
            "普通用户": "职场人士、想学AI工具的人",
            "开发者": "AI开发者、程序员",
            "企业老板": "企业负责人、创业者",
        }[segment]
        item["target_audience"] = f"{segment}｜{detail}"[:200]
    else:
        item["target_audience"] = ta[:200]

    # 把内容目的落到 recommended_angle / business_value，不改库表也能展示
    purpose_label = {
        "流量": "流量｜帮助更多人理解AI",
        "信任": "信任｜展示技术能力",
        "转化": "转化｜展示企业AI解决思路",
    }[purpose]
    if not item.get("recommended_angle"):
        item["recommended_angle"] = purpose_label
    if not item.get("business_value"):
        item["business_value"] = purpose_label

    return item


async def run_topic_agent(
    count: int = 10, keywords: list[str] | None = None
) -> list[TopicCreate]:
    """生成选题列表。优先 LLM，失败则降级 Mock。生成后自动做真实性校验。"""
    raw_items: list[dict[str, Any]] = []

    try:
        if llm.provider != "mock" and llm.api_key:
            raw = await llm.chat_json(
                _SYSTEM_PROMPT,
                _build_user_prompt(count, keywords),
            )
            if isinstance(raw, list) and len(raw) > 0:
                raw_items = raw[:count]
    except Exception as e:
        logger.warning(f"LLM topic generation failed: {e}, falling back to mock")

    if not raw_items:
        pool = _MOCK_POOL.copy()
        random.shuffle(pool)
        raw_items = pool[: min(count, len(pool))]

    normalized = [_normalize_audience_fields(item) for item in raw_items]
    validated = [validate_topic_authenticity(item) for item in normalized]
    return [_dict_to_topic(item) for item in validated]


def _dict_to_topic(d: dict) -> TopicCreate:
    personal_fit = float(
        d.get("personal_fit_score") or d.get("personal_fit") or 0
    )
    business_value_score = float(
        d.get("business_value_score") or d.get("hot_score") or 0
    )
    why_me = d.get("why_me", "")

    return TopicCreate(
        title=d.get("title", ""),
        hook=d.get("hook", ""),
        reason=why_me or d.get("reason", ""),
        target_audience=d.get("target_audience", ""),
        hot_score=business_value_score,
        personal_fit=personal_fit,
        story_score=0.0,
        business_value=d.get("business_value"),
        business_value_score=business_value_score,
        recommended_angle=d.get("recommended_angle"),
        why_me=why_me,
        why_stop=d.get("why_stop"),
        story_angle=d.get("story_angle"),
        needs_review=bool(d.get("needs_review", False)),
        risk_check=d.get("risk_check"),
    )
