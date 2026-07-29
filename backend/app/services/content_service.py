from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.models.content import Content
from app.models.video import Video
from app.schemas.content import ContentCreate, ContentUpdate, AnalyticsSummary


async def create_content(db: AsyncSession, data: ContentCreate) -> Content:
    content = Content(**data.model_dump())
    db.add(content)
    await db.flush()
    return content


async def list_contents(db: AsyncSession, limit: int = 20, offset: int = 0) -> list[Content]:
    result = await db.execute(
        select(Content).order_by(desc(Content.created_at)).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def get_content(db: AsyncSession, content_id: int) -> Content | None:
    return await db.get(Content, content_id)


async def find_content_by_match_key(db: AsyncSession, match_key: str) -> Content | None:
    """按 match_key 查找，供后续平台数据回流对齐。"""
    result = await db.execute(
        select(Content).where(Content.match_key == match_key).limit(1)
    )
    return result.scalar_one_or_none()


async def find_content_by_title(
    db: AsyncSession,
    title: str,
    platform: str | None = None,
) -> Content | None:
    """按发布标题（可选平台）查找，供抖音/小红书复盘对齐。"""
    q = select(Content).where(Content.title == title)
    if platform:
        q = q.where(Content.platform == platform)
    result = await db.execute(q.limit(1))
    return result.scalar_one_or_none()


async def update_content(db: AsyncSession, content_id: int, data: ContentUpdate) -> Content:
    content = await db.get(Content, content_id)
    if not content:
        raise ValueError(f"Content {content_id} not found")
    for k, v in data.model_dump(exclude_none=True).items():
        setattr(content, k, v)
    await db.flush()
    return content


async def register_publish_from_video(
    db: AsyncSession,
    video_id: int,
    platforms: list[str] | None = None,
    publish_time=None,
) -> list[Content]:
    """
    把视频生成的 platform_copy 登记进 contents 表。

    之后可用 title / match_key / platform 回流播放数据做复盘。
    同一 video_id + platform 已存在则更新文案字段，不重复建行。
    """
    video = await db.get(Video, video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    copy = video.platform_copy if isinstance(video.platform_copy, dict) else None
    if not copy:
        raise ValueError(f"Video {video_id} 尚无平台文案，请先完成生产")

    wanted = platforms or ["douyin", "xiaohongshu"]
    created: list[Content] = []

    for platform in wanted:
        payload = copy.get(platform)
        if not isinstance(payload, dict) or not payload.get("title"):
            continue

        existing = await db.execute(
            select(Content)
            .where(Content.video_id == video_id, Content.platform == platform)
            .limit(1)
        )
        row = existing.scalar_one_or_none()
        fields = {
            "title": str(payload["title"]),
            "script": video.aligned_script or video.original_script,
            "body": str(payload.get("content") or ""),
            "tags": payload.get("tags") or [],
            "match_key": payload.get("match_key"),
            "platform": platform,
            "video_id": video_id,
            "video_path": video.produced_path or video.file_path,
            "publish_time": publish_time,
        }
        if row:
            for k, v in fields.items():
                if v is not None:
                    setattr(row, k, v)
            created.append(row)
        else:
            row = Content(
                **{
                    **fields,
                    "views": 0,
                    "likes": 0,
                    "comments": 0,
                    "completion_rate": 0.0,
                }
            )
            db.add(row)
            created.append(row)

    await db.flush()
    return created


async def get_analytics_summary(db: AsyncSession) -> AnalyticsSummary:
    totals = await db.execute(
        select(
            func.count(Content.id).label("total"),
            func.coalesce(func.sum(Content.views), 0).label("views"),
            func.coalesce(func.sum(Content.likes), 0).label("likes"),
            func.coalesce(func.avg(Content.completion_rate), 0).label("avg_completion"),
        )
    )
    row = totals.one()

    score_row = await db.execute(
        select(func.coalesce(func.avg(Content.completion_rate), 0))
    )
    avg_score = float(score_row.scalar() or 0)

    top_q = await db.execute(
        select(Content.title, func.sum(Content.views).label("total_views"))
        .group_by(Content.title)
        .order_by(desc("total_views"))
        .limit(5)
    )
    top_topics = [{"title": r.title, "views": int(r.total_views)} for r in top_q]

    by_platform = await db.execute(
        select(Content.platform, func.count(Content.id))
        .where(Content.platform.is_not(None))
        .group_by(Content.platform)
    )
    content_by_direction = [
        {"direction": r[0] or "unknown", "count": int(r[1])} for r in by_platform
    ]

    return AnalyticsSummary(
        total_contents=int(row.total),
        total_views=int(row.views),
        total_likes=int(row.likes),
        avg_completion_rate=round(float(row.avg_completion), 1),
        avg_score=round(avg_score, 1),
        top_topics=top_topics,
        content_by_direction=content_by_direction,
    )
