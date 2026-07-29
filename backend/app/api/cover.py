from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.cover import CoverGenerateRequest, CoverResponse
from app.services.cover_service import generate_and_save_covers
from app.services.cover_image_service import get_template_info, regenerate_template

router = APIRouter(prefix="/covers", tags=["Covers"])


@router.get("/template")
async def cover_template():
    """通用抖音封面母版（只读展示，不可选）。"""
    return get_template_info()


@router.post("/template/regenerate")
async def cover_template_regenerate():
    """强制用 Seedream 重新生成通用封面母版。"""
    try:
        return await regenerate_template()
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/generate", response_model=CoverResponse)
async def generate_covers(
    body: CoverGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    """根据选题生成封面图片（Seedream 模板 + 文案叠加）"""
    try:
        return await generate_and_save_covers(
            db, topic_id=body.topic_id, script_preview=body.script_preview
        )
    except ValueError as e:
        raise HTTPException(404, str(e))
