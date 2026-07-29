from __future__ import annotations
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.script import Script
from app.models.topic import Topic
from app.schemas.script import ScriptGenerateRequest, ScriptResponse, ScriptWithTopic
from app.services.script_service import generate_and_save_script, get_scripts_by_topic

router = APIRouter(prefix="/scripts", tags=["Scripts"])


@router.post("/generate", response_model=ScriptResponse)
async def generate_script(
    body: ScriptGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await generate_and_save_script(db, topic_id=body.topic_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("", response_model=List[ScriptWithTopic])
async def list_scripts(
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """列出已保存文案（含选题标题），供短视频生产选用。"""
    result = await db.execute(
        select(Script, Topic.title)
        .join(Topic, Topic.id == Script.topic_id)
        .order_by(desc(Script.created_at))
        .limit(limit)
    )
    rows = result.all()
    out: list[ScriptWithTopic] = []
    for script, title in rows:
        out.append(
            ScriptWithTopic(
                id=script.id,
                topic_id=script.topic_id,
                topic_title=title,
                short_script=script.short_script,
                medium_script=script.medium_script,
                long_script=script.long_script,
                created_at=script.created_at,
            )
        )
    return out


@router.get("/by-topic/{topic_id}", response_model=List[ScriptResponse])
async def get_scripts(topic_id: int, db: AsyncSession = Depends(get_db)):
    return await get_scripts_by_topic(db, topic_id=topic_id)


@router.get("/latest/{topic_id}", response_model=Optional[ScriptResponse])
async def get_latest_script(topic_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Script)
        .where(Script.topic_id == topic_id)
        .order_by(desc(Script.created_at))
        .limit(1)
    )
    return result.scalar_one_or_none()
