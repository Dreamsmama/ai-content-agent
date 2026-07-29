from __future__ import annotations
from datetime import datetime
from typing import Optional, Any, List
from pydantic import BaseModel, Field, model_validator


class AsrSegment(BaseModel):
    start: float
    end: float
    text: str


class SubtitleCue(BaseModel):
    index: int
    start: float
    end: float
    text: str
    highlight: bool = False


class CoverScheme(BaseModel):
    title: str
    cover_text: str
    cover_subtitle: str = ""
    description: str = ""
    style: str = ""
    image_prompt: str = ""


class VideoAnalysisResult(BaseModel):
    score: float = Field(..., ge=0, le=100)
    hook_score: float = Field(..., ge=0, le=100)
    authenticity_score: float = Field(0, ge=0, le=100, description="内容真实性")
    viewpoint_score: float = Field(0, ge=0, le=100, description="个人观点清晰度")
    value_score: float = Field(0, ge=0, le=100, description="明确价值")
    info_density_score: float = Field(0, ge=0, le=100, description="信息密度")
    # 兼容旧字段
    content_score: float = Field(0, ge=0, le=100)
    expression_score: float = Field(0, ge=0, le=100)
    problems: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    transcript_preview: Optional[str] = None
    duration_seconds: Optional[float] = None
    has_subtitle: Optional[bool] = None
    info_density: Optional[str] = None
    publish_ready: bool = False


class VideoUploadResponse(BaseModel):
    id: int
    file_path: str
    original_filename: Optional[str]
    original_script: Optional[str] = None
    topic: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class VideoResponse(BaseModel):
    id: int
    file_path: str
    original_filename: Optional[str]
    original_script: Optional[str] = None
    topic: Optional[str] = None
    duration: Optional[float]
    transcript: Optional[str]
    asr_segments: Optional[Any] = None
    aligned_script: Optional[str] = None
    subtitle_srt: Optional[str] = None
    subtitle_ass: Optional[str] = None
    keywords: Optional[Any] = None
    cover_image_path: Optional[str] = None
    cover_title: Optional[str] = None
    cover_main_text: Optional[str] = None
    cover_subtitle: Optional[str] = None
    cover_suggestions: Optional[Any] = None
    produced_path: Optional[str] = None
    produced_url: Optional[str] = None
    platform_copy: Optional[Any] = None  # {douyin, xiaohongshu, core_point, meta}
    score: Optional[float]
    analysis_result: Optional[Any]
    created_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="wrap")
    @classmethod
    def _attach_produced_url(cls, data, handler):
        obj = handler(data)
        path = getattr(obj, "produced_path", None)
        if path and not obj.produced_url:
            from pathlib import Path
            from app.config import settings

            try:
                rel = Path(path).resolve().relative_to(Path(settings.UPLOAD_DIR).resolve())
                obj.produced_url = f"/api/media/{rel.as_posix()}"
            except Exception:
                obj.produced_url = f"/api/media/produced/{Path(path).name}"
        return obj


class VideoProduceRequest(BaseModel):
    """可选：覆盖已上传的口播文案 / 主题后再跑生产流程。"""
    original_script: Optional[str] = None
    topic: Optional[str] = None
