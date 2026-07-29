"""
Review router — reserved for future advanced review endpoints.
e.g. batch review, comparison, historical analysis.
"""
from fastapi import APIRouter

router = APIRouter(prefix="/review", tags=["Review"])


@router.get("/health")
async def review_health():
    return {"status": "ok", "note": "Advanced review endpoints coming in Phase 2"}
