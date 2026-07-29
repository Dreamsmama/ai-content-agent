from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.topic import TopicStatus


class TopicBase(BaseModel):
    title: str
    hook: Optional[str] = None
    reason: Optional[str] = None
    target_audience: Optional[str] = None
    hot_score: float = Field(0.0, ge=0.0, le=100.0)
    business_value: Optional[str] = None
    business_value_score: float = Field(0.0, ge=0.0, le=100.0, description="商业价值评分")
    recommended_angle: Optional[str] = None

    personal_fit: float = Field(0.0, ge=0.0, le=100.0, description="人设契合度")
    story_score: float = Field(0.0, ge=0.0, le=100.0, description="故事性（兼容旧数据）")

    why_me: Optional[str] = Field(None, description="为什么适合恩瑞讲？")
    why_stop: Optional[str] = Field(None, description="为什么用户会停留？（兼容）")
    story_angle: Optional[str] = Field(None, description="实践切入点（兼容）")

    needs_review: bool = Field(False, description="是否需要人工审核（真实性风险）")
    risk_check: Optional[str] = Field(None, description="真实性校验说明")


class TopicCreate(TopicBase):
    pass


class TopicUpdate(BaseModel):
    status: Optional[TopicStatus] = None


class TopicResponse(TopicBase):
    id: int
    status: TopicStatus
    created_at: datetime

    model_config = {"from_attributes": True}


class TopicGenerateRequest(BaseModel):
    count: int = Field(10, ge=1, le=20)
    keywords: Optional[list[str]] = None
