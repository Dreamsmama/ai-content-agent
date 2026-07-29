from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.models.script import Script
from app.models.topic import Topic, TopicStatus
from app.agents.script_agent import run_script_agent


async def generate_and_save_script(db: AsyncSession, topic_id: int) -> Script:
    topic = await db.get(Topic, topic_id)
    if not topic:
        raise ValueError(f"Topic {topic_id} not found")

    data = await run_script_agent(topic_title=topic.title)
    script = Script(topic_id=topic_id, **data)
    db.add(script)
    if topic.status in (TopicStatus.pending, TopicStatus.approved):
        topic.status = TopicStatus.used
    await db.flush()
    return script


async def get_scripts_by_topic(db: AsyncSession, topic_id: int) -> list[Script]:
    result = await db.execute(
        select(Script)
        .where(Script.topic_id == topic_id)
        .order_by(desc(Script.created_at))
    )
    return list(result.scalars().all())
