"""
Cover Image Service — 拟本人动漫头像封面（抖音风）

流程（简单快速）：
1. 用你提供的本人照片 → Seedream 图生图 → 通用动漫封面母版（无人文字）
2. Cover Agent 综合选题+口播提炼封面文案，叠到母版上
3. 短视频页只展示带示例文案的预览
"""
from __future__ import annotations

import logging
import textwrap
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw, ImageFont

from app.config import settings
from app.services.seedream_service import download_image, generate_image

logger = logging.getLogger(__name__)

COVERS_DIR = Path(settings.UPLOAD_DIR) / "covers"
TEMPLATE_PATH = COVERS_DIR / "template.png"
PORTRAIT_SOURCE = COVERS_DIR / "portrait_source.png"
PREVIEW_PATH = COVERS_DIR / "template_preview.png"
_MIN_BYTES = 80_000
TARGET_W, TARGET_H = 1080, 1920

ANIME_COVER_PROMPT = (
    "Vertical 9:16 Douyin short-video cover illustration. "
    "Anime-stylized portrait of the same young East Asian man from the reference photo: "
    "messy dark fringe bangs, clear square glasses, cream t-shirt with blue graphic, "
    "friendly creator vibe, looking at camera. "
    "Character in the LOWER HALF, chest-up. "
    "UPPER HALF: empty colorful gradient space for later Chinese title overlay "
    "(warm coral-orange to teal, bold scroll-stopping Douyin aesthetic). "
    "High contrast, premium short-video thumbnail. "
    "Absolutely NO text, NO letters, NO numbers, NO watermark, NO logo."
)


def _find_cjk_font(size: int) -> ImageFont.ImageFont:
    for p in [
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    ]:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def topic_to_cover_question(topic_title: str) -> str:
    """封面文字只用选题问题/标题。"""
    t = (topic_title or "").strip().replace("\n", "")
    if len(t) > 20:
        for sep in ("？", "?", "，", ",", "：", ":"):
            if sep in t[:22]:
                head = t.split(sep)[0]
                return head + ("？" if sep in ("？", "?") else "")
        t = t[:18] + "…"
    return t or "AI实践分享"


def overlay_question(bg_path: Path, question: str, output_path: Path) -> Path:
    """在动漫母版上叠选题问题大字（白字黑边，抖音常见）。"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.open(bg_path).convert("RGBA").resize(
        (TARGET_W, TARGET_H), Image.Resampling.LANCZOS
    )
    # 上半区轻微暗化（标题下移后，暗化区域同步下延）
    dim = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(dim).rectangle([(0, 0), (TARGET_W, 920)], fill=(0, 0, 0, 90))
    canvas = Image.alpha_composite(canvas, dim)

    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    q = (question or "").strip() or "AI实践分享"
    font = _find_cjk_font(88 if len(q) <= 10 else 68 if len(q) <= 16 else 56)
    lines = textwrap.wrap(q, width=9) or [q]
    line_h = int(getattr(font, "size", 64) * 1.28)
    # 标题放在上半偏中：避开顶部平台 UI，又在人物脸部之上
    y = 380
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        x = (TARGET_W - (bbox[2] - bbox[0])) // 2
        for dx, dy in [(-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3)]:
            draw.text((x + dx, y + dy), line, font=font, fill=(0, 0, 0, 240))
        draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))
        y += line_h

    Image.alpha_composite(canvas, ov).convert("RGB").save(output_path, format="PNG", quality=95)
    return output_path


async def ensure_template(*, force: bool = False) -> Path:
    """用本人照片生成动漫风通用封面母版（无文字）。"""
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    if not force and TEMPLATE_PATH.exists() and TEMPLATE_PATH.stat().st_size >= _MIN_BYTES:
        return TEMPLATE_PATH
    if not PORTRAIT_SOURCE.exists():
        raise RuntimeError("缺少本人照片 uploads/covers/portrait_source.png")

    logger.info("Generating anime Douyin cover template via Seedream...")
    result = await generate_image(
        ANIME_COVER_PROMPT,
        reference_image=str(PORTRAIT_SOURCE),
        size="1440x2560",
        watermark=False,
    )
    url = result.get("url")
    if not url:
        raise RuntimeError("Seedream 未返回图片")
    await download_image(url, TEMPLATE_PATH)

    # 刷新示例预览
    overlay_question(TEMPLATE_PATH, "AI落地为什么总失败？", PREVIEW_PATH)
    return TEMPLATE_PATH


def get_template_info() -> dict[str, Any]:
    ready = PREVIEW_PATH.exists() or TEMPLATE_PATH.exists()
    return {
        "ready": ready,
        "image_url": "/api/media/covers/template.png" if TEMPLATE_PATH.exists() else None,
        "preview_url": (
            "/api/media/covers/template_preview.png" if PREVIEW_PATH.exists() else None
        ),
        "portrait_url": (
            "/api/media/covers/portrait_source.png" if PORTRAIT_SOURCE.exists() else None
        ),
        "description": "拟本人动漫封面母版（示例文案）；生产时自动换成选题问题",
    }


async def regenerate_template(video_path: Optional[str] = None) -> dict[str, Any]:
    _ = video_path
    await ensure_template(force=True)
    return get_template_info()


async def generate_cover_for_topic(
    topic_title: str,
    script_preview: str = "",
    *,
    video_id: Optional[int] = None,
    video_path: Optional[str] = None,
    force_new_template: bool = False,
) -> dict[str, Any]:
    """生产封面：Cover Agent 提炼文案 + 母版叠字。"""
    _ = video_path

    # 文案由 Cover Agent 综合选题 + 口播生成；失败时回退到选题截断
    from app.agents.cover_agent import extract_cover_copy

    try:
        copy = await extract_cover_copy(topic_title, script_preview)
    except Exception as e:
        logger.warning(f"Cover Agent failed, fallback to topic title: {e}")
        copy = {}

    overlay_text = (
        str(copy.get("cover_text") or copy.get("cover_title") or "").strip()
        or topic_to_cover_question(topic_title)
    )

    template = await ensure_template(force=force_new_template)

    suffix = f"video_{video_id}" if video_id else f"topic_{hash(topic_title) & 0xFFFFFFFF:x}"
    out_path = COVERS_DIR / f"cover_{suffix}.png"
    overlay_question(template, overlay_text, out_path)

    # 保持示例预览存在
    if not PREVIEW_PATH.exists():
        overlay_question(template, "AI落地为什么总失败？", PREVIEW_PATH)

    rel = out_path.relative_to(Path(settings.UPLOAD_DIR)).as_posix()
    return {
        "title": str(copy.get("title") or topic_title)[:30],
        "cover_text": overlay_text,
        "cover_title": overlay_text,
        "cover_subtitle": str(copy.get("cover_subtitle") or ""),
        "description": str(copy.get("description") or f"{topic_title} #AI #实践"),
        "image_prompt": str(copy.get("image_prompt") or ""),
        "extracted_core_point": str(copy.get("extracted_core_point") or ""),
        "click_reason": str(copy.get("click_reason") or ""),
        "image_path": str(out_path),
        "image_url": f"/api/media/{rel}",
        "template_path": str(template),
    }
