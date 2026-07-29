"""
Video Service — 上传 + 短视频生产流水线

流程：video + script → ASR → Alignment → Subtitles → Cover → Compose → Review → Publish Copy
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.video import Video
from app.agents.alignment_agent import run_alignment_agent
from app.agents.subtitle_agent import run_subtitle_agent
from app.agents.review_agent import run_review_agent
from app.agents.publish_copy_agent import run_publish_copy_agent
from app.services.cover_image_service import generate_cover_for_topic
from app.services.video_compose_service import compose_produced_video
from app.services.whisper_service import transcribe_with_segments

logger = logging.getLogger(__name__)


async def save_upload(
    db: AsyncSession,
    file: UploadFile,
    original_script: str | None = None,
    topic: str | None = None,
) -> Video:
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_name = Path(file.filename).name if file.filename else "upload.mp4"
    dest = upload_dir / safe_name
    counter = 1
    while dest.exists():
        stem, suffix = Path(safe_name).stem, Path(safe_name).suffix
        dest = upload_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    video = Video(
        file_path=str(dest),
        original_filename=file.filename,
        original_script=(original_script or "").strip() or None,
        topic=(topic or "").strip() or None,
    )
    db.add(video)
    await db.flush()
    return video


async def run_transcription(db: AsyncSession, video_id: int) -> Video:
    """ASR：保存完整文本 + 带时间戳分段。"""
    video = await db.get(Video, video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    result = await transcribe_with_segments(video.file_path)
    video.transcript = result.get("text")
    video.asr_segments = result.get("segments") or []
    await db.flush()
    return video


async def produce_video(
    db: AsyncSession,
    video_id: int,
    original_script: str | None = None,
    topic: str | None = None,
) -> Video:
    """
    完整生产流程：
    ASR → Alignment → Subtitles → Seedream Cover → Compose(成品) → Review → 抖音/小红书文案
    """
    video = await db.get(Video, video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    if original_script is not None:
        video.original_script = original_script.strip() or None
    if topic is not None:
        video.topic = topic.strip() or None

    # 1) ASR
    if not video.asr_segments or not video.transcript:
        logger.info(f"Video {video_id}: running ASR")
        asr = await transcribe_with_segments(video.file_path)
        video.transcript = asr.get("text")
        video.asr_segments = asr.get("segments") or []

    script = video.original_script or video.transcript or ""

    # 2) Alignment：字幕以实际口播(ASR)为准，口播文案只纠方言/同音
    logger.info(f"Video {video_id}: aligning script")
    alignment = await run_alignment_agent(
        original_script=video.original_script,
        asr_segments=video.asr_segments or [],
        asr_text=video.transcript,
    )
    video.aligned_script = alignment.get("aligned_text")
    cues = alignment.get("cues") or []

    # 3) Subtitles
    logger.info(f"Video {video_id}: generating subtitles")
    subtitles = await run_subtitle_agent(
        cues=cues,
        script=video.aligned_script or script,
    )
    video.subtitle_srt = subtitles.get("srt")
    video.subtitle_ass = subtitles.get("ass")
    video.keywords = subtitles.get("keywords") or []

    ass_path, srt_path = _write_subtitle_files(video)

    # 4) Cover — 本人出镜 + 抖音背景 + 选题问题
    logger.info(f"Video {video_id}: generating Douyin cover with portrait")
    cover = await generate_cover_for_topic(
        topic_title=video.topic or (video.original_filename or "短视频"),
        script_preview=video.aligned_script or script,
        video_id=video_id,
        video_path=video.file_path,
    )
    video.cover_image_path = cover.get("image_path")
    video.cover_title = cover.get("title")
    video.cover_main_text = cover.get("cover_text")
    video.cover_subtitle = cover.get("cover_subtitle")
    video.cover_suggestions = cover

    # 5) Compose — 封面片头 + 烧录字幕成品视频
    logger.info(f"Video {video_id}: composing final video")
    produced = await compose_produced_video(
        source_video=video.file_path,
        cover_image=video.cover_image_path,
        subtitle_ass_path=str(ass_path) if ass_path else (
            str(srt_path) if srt_path else None
        ),
        video_id=video_id,
    )
    video.produced_path = produced

    # 6) Review
    logger.info(f"Video {video_id}: reviewing")
    analysis = await run_review_agent(
        file_path=video.produced_path or video.file_path,
        transcript=video.aligned_script or video.transcript,
        original_script=video.original_script,
        has_generated_subtitle=bool(video.subtitle_srt),
    )
    video.score = analysis.score
    video.duration = analysis.duration_seconds
    video.analysis_result = {
        **analysis.model_dump(),
        "alignment_corrections": alignment.get("corrections") or [],
        "keywords": video.keywords,
        "produced_path": video.produced_path,
    }

    # 7) 抖音 / 小红书发布文案（标题 + 正文 + 标签，附带复盘 match_key）
    logger.info(f"Video {video_id}: generating Douyin/XHS publish copy")
    cover_hint = ""
    if isinstance(cover, dict):
        bits = [
            cover.get("cover_text") or cover.get("cover_title") or "",
            cover.get("extracted_core_point") or "",
            cover.get("click_reason") or "",
        ]
        cover_hint = " / ".join(b for b in bits if b)
    try:
        video.platform_copy = await run_publish_copy_agent(
            topic_title=video.topic or (video.original_filename or "短视频"),
            script_preview=video.aligned_script or script,
            cover_hint=cover_hint,
        )
    except Exception as e:
        logger.warning(f"Video {video_id}: publish copy failed: {e}")
        video.platform_copy = None

    await db.flush()
    return video


def _write_subtitle_files(video: Video) -> tuple[Path | None, Path | None]:
    """把 SRT/ASS 落到磁盘，路径与视频同目录。返回 (ass_path, srt_path)。"""
    ass_path: Path | None = None
    srt_path: Path | None = None
    try:
        base = Path(video.file_path)
        if video.subtitle_srt:
            srt_path = base.with_suffix(".srt")
            srt_path.write_text(video.subtitle_srt, encoding="utf-8")
        if video.subtitle_ass:
            ass_path = base.with_suffix(".ass")
            ass_path.write_text(video.subtitle_ass, encoding="utf-8")
    except Exception as e:
        logger.warning(f"Failed to write subtitle files: {e}")
    return ass_path, srt_path


async def review_video(db: AsyncSession, video_id: int) -> Video:
    """
    兼容旧接口：若尚无生产产物，走完整生产流程；
    若已有字幕，仅重新跑 Review。
    """
    video = await db.get(Video, video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    if not video.subtitle_srt:
        return await produce_video(db, video_id)

    analysis = await run_review_agent(
        file_path=video.file_path,
        transcript=video.aligned_script or video.transcript,
        original_script=video.original_script,
        has_generated_subtitle=True,
    )
    video.score = analysis.score
    video.duration = analysis.duration_seconds
    video.analysis_result = analysis.model_dump()
    await db.flush()
    return video
