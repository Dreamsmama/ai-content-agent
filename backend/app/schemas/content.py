from __future__ import annotations
from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class ContentCreate(BaseModel):
    title: str
    script: Optional[str] = None
    video_path: Optional[str] = None
    topic_id: Optional[int] = None
    video_id: Optional[int] = None
    platform: Optional[str] = Field(None, description="douyin | xiaohongshu")
    body: Optional[str] = None
    tags: Optional[List[str]] = None
    match_key: Optional[str] = None
    external_id: Optional[str] = None
    publish_time: Optional[datetime] = None
    views: int = 0
    likes: int = 0
    comments: int = 0
    completion_rate: float = Field(0.0, ge=0.0, le=100.0)


class ContentUpdate(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    tags: Optional[List[str]] = None
    platform: Optional[str] = None
    match_key: Optional[str] = None
    external_id: Optional[str] = None
    views: Optional[int] = None
    likes: Optional[int] = None
    comments: Optional[int] = None
    completion_rate: Optional[float] = None
    publish_time: Optional[datetime] = None


class ContentResponse(BaseModel):
    id: int
    title: str
    script: Optional[str]
    video_path: Optional[str]
    topic_id: Optional[int]
    video_id: Optional[int]
    platform: Optional[str] = None
    body: Optional[str] = None
    tags: Optional[Any] = None
    match_key: Optional[str] = None
    external_id: Optional[str] = None
    publish_time: Optional[datetime]
    views: int
    likes: int
    comments: int
    completion_rate: float
    created_at: datetime

    model_config = {"from_attributes": True}


class AnalyticsSummary(BaseModel):
    total_contents: int
    total_views: int
    total_likes: int
    avg_completion_rate: float
    avg_score: float
    top_topics: list[dict]
    content_by_direction: list[dict]


class RegisterPublishRequest(BaseModel):
    """从视频的 platform_copy 登记到数据分析表，便于后续按标题/match_key 回流。"""
    platforms: Optional[List[str]] = Field(
        default=None,
        description="默认 douyin + xiaohongshu；可只登记部分平台",
    )
    publish_time: Optional[datetime] = None
