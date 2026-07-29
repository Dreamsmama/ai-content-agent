from fastapi import APIRouter
from .topic import router as topic_router
from .script import router as script_router
from .video import router as video_router
from .analytics import router as analytics_router
from .cover import router as cover_router

api_router = APIRouter()
api_router.include_router(topic_router)
api_router.include_router(script_router)
api_router.include_router(video_router)
api_router.include_router(analytics_router)
api_router.include_router(cover_router)

__all__ = ["api_router"]
