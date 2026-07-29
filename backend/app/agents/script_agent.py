"""
Script Agent — 口播文案生成

生成三个版本：30s / 60s / 3min
结构：Hook → 问题 → 个人观点 → 案例 → 总结
"""
from __future__ import annotations

from app.config import ACCOUNT_PROFILE, profile_to_prompt_str
from app.services.llm_service import llm

_SYSTEM_PROMPT = """你是一位专业的短视频口播文案撰写师，服务 AI应用开发者 / FDE实践者 个人账号。

严格规则：
1. 这是真实个人账号，禁止编造主理人的经历、客户、年限、用户数、节省成本等数据
2. 严格遵循账号画像中的【禁止事项】和【禁止表述】
3. 只引用画像中的背景能力，禁止销售、人事、职业转型、励志成长叙事
4. 举例用「我最近开发了」「我测试了」「在实际项目中发现」等真实实践口吻
5. 口语化、有技术观点、有实践依据，不写咨询顾问口吻，不做空泛趋势分析
6. 必须严格遵循：Hook(前3秒) → 问题 → 个人观点 → 实践观察 → 总结
7. 输出合法 JSON，不包含其他文字"""


def _build_user_prompt(topic_title: str) -> str:
    return f"""
{profile_to_prompt_str()}

选题：{topic_title}

请生成三个版本的口播文案：
1. short_script：30秒版本，约150字
2. medium_script：60秒版本，约300字
3. long_script：3分钟深度版本，约900字

每个版本都必须包含：
- 前3秒 Hook（直接开口就是冲突/数字/问题）
- 问题陈述
- 个人观点（用第一人称，有个人经历支撑）
- 具体案例
- 总结 + 互动引导

输出格式：{{"short_script":"...","medium_script":"...","long_script":"..."}}
"""


# ── Mock fallback ───────────────────────────────────────────────────────────

def _mock_scripts(title: str) -> dict[str, str]:
    name = ACCOUNT_PROFILE["name"]
    positioning = ACCOUNT_PROFILE["position"]
    return {
        "short_script": (
            f"【{title}】\n\n"
            f"很多人以为 AI 就是 ChatGPT，大错特错。\n\n"
            f"真正的 AI 落地，需要场景理解、流程嵌入、结果可控。\n\n"
            f"我是{name}，{positioning}，这件事我想和你说清楚。"
        ),
        "medium_script": (
            f"【{title}】\n\n"
            f"先问你一个问题：你用 AI，是在「试玩」，还是在「解决问题」？\n\n"
            f"大多数人停留在试玩——问问题、聊聊天，然后觉得没用。\n\n"
            f"真正有价值的用法，是把 AI 嵌进你的工作流。\n\n"
            f"我做 AI 应用和 Agent 方案时踩过很多坑，核心就一条：先找高频痛点，再嵌 AI。\n\n"
            f"具体怎么做？评论区告诉我你的场景，我来拆给你看。\n\n"
            f"我是{name}，关注我，持续分享 AI 落地实践。"
        ),
        "long_script": (
            f"【{title}】\n\n"
            f"--- 前3秒 Hook ---\n"
            f"你有没有花了大量时间研究 AI，最后却发现什么都没落地？\n\n"
            f"--- 问题 ---\n"
            f"这不是你的问题，是方法论的问题。\n"
            f"大多数 AI 教程教你的是「怎么用工具」，\n"
            f"但没有告诉你「在哪个场景用、用到什么程度」。\n\n"
            f"--- 个人观点 ---\n"
            f"我的核心方法叫 FDE：Flow（流程）、Data（数据）、Experience（体验）。\n"
            f"AI 不是独立存在的，它必须嵌入一个具体的业务流程里，才能产生价值。\n\n"
            f"--- 实践观察 ---\n"
            f"举个例子，我最近在做内容生产 Agent 时，把重复的草稿生成交给工具。\n"
            f"自己专注在结构设计和审核上，效率确实提升了不少。\n"
            f"不是 AI 替代人，而是把重复环节自动化。\n\n"
            f"--- 总结 ---\n"
            f"记住这个公式：找到你最高频的工作 → 拆解成流程 → 找 AI 能替代的环节 → 嵌入、测试、迭代。\n"
            f"别追新工具，先把手边的工作流跑通。\n\n"
            f"我是{name}，如果你也在做 AI 落地，欢迎来私信交流。"
        ),
    }


# ── Agent entry point ───────────────────────────────────────────────────────

async def run_script_agent(topic_title: str) -> dict[str, str]:
    """根据选题标题生成三版口播文案。"""
    try:
        if llm.provider != "mock" and llm.api_key:
            result = await llm.chat_json(_SYSTEM_PROMPT, _build_user_prompt(topic_title))
            if isinstance(result, dict) and "short_script" in result:
                return result
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"LLM script generation failed: {e}, falling back to mock")

    return _mock_scripts(topic_title)
