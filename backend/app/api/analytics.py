from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.content import (
    ContentCreate,
    ContentUpdate,
    ContentResponse,
    AnalyticsSummary,
    RegisterPublishRequest,
)
from app.services.content_service import (
    create_content,
    list_contents,
    get_content,
    update_content,
    get_analytics_summary,
    register_publish_from_video,
    find_content_by_match_key,
    find_content_by_title,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
async def analytics_summary(db: AsyncSession = Depends(get_db)):
    """获取内容总体数据分析"""
    return await get_analytics_summary(db)


@router.get("/contents", response_model=List[ContentResponse])
async def list_content_records(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    return await list_contents(db, limit=limit, offset=offset)


@router.post("/contents", response_model=ContentResponse)
async def create_content_record(
    body: ContentCreate,
    db: AsyncSession = Depends(get_db),
):
    return await create_content(db, data=body)


@router.post("/contents/from-video/{video_id}", response_model=List[ContentResponse])
async def register_from_video(
    video_id: int,
    body: Optional[RegisterPublishRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    从视频 platform_copy 登记抖音/小红书内容到复盘表。
    之后可用 title / match_key 回流播放数据。
    """
    req = body or RegisterPublishRequest()
    try:
        rows = await register_publish_from_video(
            db,
            video_id=video_id,
            platforms=req.platforms,
            publish_time=req.publish_time,
        )
        return rows
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/contents/lookup", response_model=Optional[ContentResponse])
async def lookup_content(
    title: Optional[str] = Query(None, description="按发布标题查找"),
    match_key: Optional[str] = Query(None, description="按 platform_copy.match_key 查找"),
    platform: Optional[str] = Query(None, description="douyin | xiaohongshu"),
    db: AsyncSession = Depends(get_db),
):
    """复盘对齐入口：按标题或 match_key 找到已登记内容，再 PATCH 写入播放数据。"""
    if match_key:
        return await find_content_by_match_key(db, match_key)
    if title:
        return await find_content_by_title(db, title=title, platform=platform)
    raise HTTPException(400, "请提供 title 或 match_key")


@router.patch("/contents/{content_id}", response_model=ContentResponse)
async def update_content_record(
    content_id: int,
    body: ContentUpdate,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await update_content(db, content_id=content_id, data=body)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/contents/{content_id}", response_model=ContentResponse)
async def get_content_record(content_id: int, db: AsyncSession = Depends(get_db)):
    content = await get_content(db, content_id)
    if not content:
        raise HTTPException(404, "Content not found")
    return content
