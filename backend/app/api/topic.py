from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.topic import TopicResponse, TopicGenerateRequest, TopicUpdate
from app.services.topic_service import generate_and_save_topics, list_topics, get_topic

router = APIRouter(prefix="/topics", tags=["Topics"])


@router.get("", response_model=List[TopicResponse])
async def get_topics(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    return await list_topics(db, limit=limit, offset=offset)


@router.post("/generate", response_model=List[TopicResponse])
async def generate_topics(
    body: TopicGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    """触发 Topic Agent 生成选题并保存到数据库"""
    return await generate_and_save_topics(db, count=body.count, keywords=body.keywords)


@router.get("/{topic_id}", response_model=TopicResponse)
async def get_single_topic(topic_id: int, db: AsyncSession = Depends(get_db)):
    topic = await get_topic(db, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    return topic


@router.patch("/{topic_id}", response_model=TopicResponse)
async def update_topic_status(
    topic_id: int,
    body: TopicUpdate,
    db: AsyncSession = Depends(get_db),
):
    topic = await get_topic(db, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    if body.status is not None:
        topic.status = body.status
    await db.flush()
    return topic
