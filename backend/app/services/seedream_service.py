"""
Seedream Service — 火山方舟图片生成（封面背景）
"""
from __future__ import annotations

import base64
import logging
from pathlib import Path
from typing import Any, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

ARK_IMAGES_URL = "https://ark.cn-beijing.volces.com/api/v3/images/generations"

# 抖音竖屏封面背景：鲜艳吸睛，给人像留下半空间，禁止文字/logo
COVER_TEMPLATE_PROMPT = (
    "Vertical 9:16 Douyin short-video COVER BACKGROUND only, no people. "
    "Bold scroll-stopping Chinese short-video aesthetic: vibrant gradient "
    "from electric orange-coral on top to deep teal-navy at bottom, "
    "soft light streaks and subtle bokeh particles, high contrast, premium creator look. "
    "Upper half more colorful for title text overlay later; lower half slightly darker "
    "and cleaner for a person cutout to be placed later. "
    "Full-bleed continuous background, edge to edge, photographic lighting. "
    "CRITICAL: absolutely no text, no Chinese characters, no letters, no numbers, "
    "no watermark, no logo, no Douyin/TikTok mark, no people, no faces, no hands, "
    "no empty white/black rectangles, no frames, no UI panels."
)


async def generate_image(
    prompt: str,
    *,
    reference_image: Optional[str] = None,
    size: str = "1440x2560",
    watermark: bool = False,
) -> dict[str, Any]:
    """
    调用 Seedream 生成图片。

    Returns:
        {"url": "...", "b64": "..."} 至少其一
    """
    api_key = settings.SEEDREAM_API_KEY or settings.LLM_API_KEY
    if not settings.SEEDREAM_ENABLED:
        raise RuntimeError("SEEDREAM_ENABLED=false，无法生成 Seedream 封面")
    if not api_key:
        raise RuntimeError("缺少 SEEDREAM_API_KEY / LLM_API_KEY，无法调用 Seedream")

    payload: dict[str, Any] = {
        "model": settings.SEEDREAM_MODEL,
        "prompt": prompt,
        "size": size,
        "watermark": watermark,
        "response_format": "url",
        "sequential_image_generation": "disabled",
    }
    if reference_image:
        if reference_image.startswith(("http://", "https://")):
            payload["image"] = reference_image
        else:
            path = Path(reference_image)
            if path.exists():
                raw = path.read_bytes()
                b64 = base64.b64encode(raw).decode("ascii")
                suffix = path.suffix.lower().lstrip(".") or "png"
                if suffix == "jpg":
                    suffix = "jpeg"
                payload["image"] = f"data:image/{suffix};base64,{b64}"

    logger.info(f"Seedream generate: model={settings.SEEDREAM_MODEL} size={size}")
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            ARK_IMAGES_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        if resp.status_code >= 400:
            logger.error(f"Seedream error {resp.status_code}: {resp.text[:500]}")
            resp.raise_for_status()
        data = resp.json()

    items = data.get("data") or []
    if not items:
        raise RuntimeError(f"Seedream returned empty data: {data}")

    item = items[0]
    return {"url": item.get("url"), "b64": item.get("b64_json")}


async def download_image(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    logger.info(f"Seedream image saved: {dest} ({dest.stat().st_size} bytes)")
    return dest
