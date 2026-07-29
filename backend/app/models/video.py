from datetime import datetime
from typing import Any, Optional
from sqlalchemy import String, Float, DateTime, JSON, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import Base


class Video(Base):
    __tablename__ = "videos"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500), nullable=True)

    # 用户提供的原始口播文案（字幕对齐基准）
    original_script: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 主题 / 选题标题（封面生成用）
    topic: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    transcript: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # ASR 原文
    asr_segments: Mapped[Any] = mapped_column(JSON, nullable=True)  # [{start,end,text}]
    aligned_script: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 字幕产物
    subtitle_srt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subtitle_ass: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    keywords: Mapped[Any] = mapped_column(JSON, nullable=True)  # 高亮关键词

    # 封面产物
    cover_image_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    cover_title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cover_main_text: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    cover_subtitle: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    cover_suggestions: Mapped[Any] = mapped_column(JSON, nullable=True)  # 兼容旧数据

    # 成品视频（封面片头 + 烧录字幕）
    produced_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # 多平台发布文案：{douyin, xiaohongshu, core_point, meta}
    platform_copy: Mapped[Any] = mapped_column(JSON, nullable=True)

    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    analysis_result: Mapped[Any] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
