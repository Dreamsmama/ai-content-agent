from __future__ import annotations
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, File
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.video import Video
from app.schemas.video import VideoUploadResponse, VideoResponse, VideoProduceRequest
from app.services.video_service import (
    save_upload,
    review_video as svc_review,
    run_transcription,
    produce_video,
)

router = APIRouter(prefix="/videos", tags=["Videos"])

_ALLOWED = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


@router.post("/upload", response_model=VideoUploadResponse)
async def upload_video(
    file: UploadFile = File(...),
    original_script: Optional[str] = Form(None),
    topic: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """上传视频，可附带原始口播文案与主题。"""
    if file.filename:
        ext = Path(file.filename).suffix.lower()
        if ext not in _ALLOWED:
            raise HTTPException(400, f"不支持的格式 '{ext}'，允许：{_ALLOWED}")
    return await save_upload(
        db, file=file, original_script=original_script, topic=topic
    )


@router.get("", response_model=list[VideoResponse])
async def list_videos(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Video).order_by(Video.created_at.desc()).limit(50))
    return list(result.scalars().all())


@router.post("/produce/{video_id}", response_model=VideoResponse)
async def produce(
    video_id: int,
    body: Optional[VideoProduceRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    短视频生产流水线：
    ASR → Alignment → Subtitles → Seedream Cover → Compose → Review
    """
    body = body or VideoProduceRequest()
    try:
        return await produce_video(
            db,
            video_id=video_id,
            original_script=body.original_script,
            topic=body.topic,
        )
    except ValueError as e:
        raise HTTPException(404, str(e))
    except FileNotFoundError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(500, str(e))


@router.post("/review/{video_id}", response_model=VideoResponse)
async def review_video(video_id: int, db: AsyncSession = Depends(get_db)):
    """兼容旧接口：无字幕时自动跑完整生产流程。"""
    try:
        return await svc_review(db, video_id=video_id)
    except ValueError as e:
        raise HTTPException(404, str(e))
    except FileNotFoundError as e:
        raise HTTPException(422, str(e))


@router.post("/transcribe/{video_id}", response_model=VideoResponse)
async def transcribe_video(video_id: int, db: AsyncSession = Depends(get_db)):
    """单独触发 ASR（含时间戳分段）。"""
    try:
        return await run_transcription(db, video_id=video_id)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/{video_id}/subtitles.srt")
async def download_srt(video_id: int, db: AsyncSession = Depends(get_db)):
    video = await db.get(Video, video_id)
    if not video or not video.subtitle_srt:
        raise HTTPException(404, "SRT 字幕不存在，请先运行生产流程")
    return PlainTextResponse(
        video.subtitle_srt,
        media_type="application/x-subrip",
        headers={
            "Content-Disposition": f'attachment; filename="video_{video_id}.srt"'
        },
    )


@router.get("/{video_id}/subtitles.ass")
async def download_ass(video_id: int, db: AsyncSession = Depends(get_db)):
    video = await db.get(Video, video_id)
    if not video or not video.subtitle_ass:
        raise HTTPException(404, "ASS 字幕不存在，请先运行生产流程")
    return PlainTextResponse(
        video.subtitle_ass,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="video_{video_id}.ass"'
        },
    )


@router.get("/{video_id}", response_model=VideoResponse)
async def get_video(video_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Video).where(Video.id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        raise HTTPException(404, "Video not found")
    return video
