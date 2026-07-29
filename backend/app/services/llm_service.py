"""
LLM Service — 统一大模型调用抽象。

通过环境变量 LLM_PROVIDER 切换：
  mock      → 固定返回 Mock 数据（默认，无需 API Key）
  openai    → 调用 OpenAI Chat Completions
  anthropic → 调用 Anthropic Messages
  qwen      → 调用阿里云通义千问（OpenAI 兼容接口）

用法：
    from app.services.llm_service import llm
    text = await llm.chat(system_prompt, user_prompt)
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict

from app.config import settings

logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self) -> None:
        self.provider = settings.LLM_PROVIDER
        self.model = settings.LLM_MODEL
        self.api_key = settings.LLM_API_KEY
        self._client: Any = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def chat(self, system: str, user: str) -> str:
        """
        Send a chat request and return the assistant's text reply.
        Falls back to mock if provider is 'mock' or API key is missing.
        """
        if self.provider == "mock" or not self.api_key:
            logger.info("LLM provider=mock (no API key configured)")
            return f"[MOCK RESPONSE]\nsystem={system[:80]}...\nuser={user[:80]}..."

        if self.provider == "openai":
            return await self._openai_chat(system, user)
        elif self.provider == "anthropic":
            return await self._anthropic_chat(system, user)
        elif self.provider == "qwen":
            return await self._qwen_chat(system, user)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

    async def chat_json(self, system: str, user: str) -> Any:
        """
        Same as chat() but automatically parses the response as JSON.
        Strips markdown code fences if present.
        """
        raw = await self.chat(system, user)
        return _parse_json_response(raw)

    # ------------------------------------------------------------------
    # Provider implementations
    # ------------------------------------------------------------------

    async def _openai_chat(self, system: str, user: str) -> str:
        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise RuntimeError("openai package not installed. Run: pip install openai")

        if self._client is None:
            kwargs: dict = {"api_key": self.api_key}
            if settings.LLM_BASE_URL:
                kwargs["base_url"] = settings.LLM_BASE_URL
            self._client = AsyncOpenAI(**kwargs)

        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.7,
            timeout=90.0,
        )
        return resp.choices[0].message.content or ""

    async def _anthropic_chat(self, system: str, user: str) -> str:
        try:
            import anthropic
        except ImportError:
            raise RuntimeError("anthropic package not installed. Run: pip install anthropic")

        if self._client is None:
            self._client = anthropic.AsyncAnthropic(api_key=self.api_key)

        msg = await self._client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return msg.content[0].text

    async def _qwen_chat(self, system: str, user: str) -> str:
        """
        通义千问通过 OpenAI 兼容接口调用。
        需要设置 LLM_MODEL=qwen-max 等
        """
        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise RuntimeError("openai package not installed. Run: pip install openai")

        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.api_key,
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.7,
            timeout=90.0,
        )
        return resp.choices[0].message.content or ""


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _parse_json_response(text: str) -> Any:
    """Strip markdown fences and parse JSON."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last fence lines
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        text = "\n".join(inner)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Failed to parse LLM response as JSON, returning raw text")
        return text


# Singleton instance used across agents
llm = LLMService()
