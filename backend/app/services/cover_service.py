from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cover import Cover
from app.models.topic import Topic
from app.services.cover_image_service import generate_cover_for_topic


async def generate_and_save_covers(
    db: AsyncSession, topic_id: int, script_preview: str = ""
) -> Cover:
    topic = await db.get(Topic, topic_id)
    if not topic:
        raise ValueError(f"Topic {topic_id} not found")

    cover_data = await generate_cover_for_topic(
        topic_title=topic.title,
        script_preview=script_preview,
    )
    cover = Cover(topic_id=topic_id, suggestions=cover_data)
    db.add(cover)
    await db.flush()
    return cover
