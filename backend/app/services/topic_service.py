from __future__ import annotations
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.models.topic import Topic
from app.schemas.topic import TopicCreate
from app.agents.topic_agent import run_topic_agent


async def generate_and_save_topics(
    db: AsyncSession, count: int = 10, keywords: list[str] | None = None
) -> List[Topic]:
    creates = await run_topic_agent(count=count, keywords=keywords)
    topics = [Topic(**tc.model_dump()) for tc in creates]
    db.add_all(topics)
    await db.flush()
    return topics


async def list_topics(db: AsyncSession, limit: int = 20, offset: int = 0) -> List[Topic]:
    result = await db.execute(
        select(Topic).order_by(desc(Topic.created_at)).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def get_topic(db: AsyncSession, topic_id: int) -> Topic | None:
    return await db.get(Topic, topic_id)
