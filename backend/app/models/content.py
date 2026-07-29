"""
Content — 记录已发布内容及数据，用于数据分析。

支持按 platform + title / match_key 对齐抖音、小红书回流数据。
"""
from datetime import datetime
from typing import Any, Optional
from sqlalchemy import String, Text, Float, Integer, DateTime, ForeignKey, JSON, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


class Content(Base):
    __tablename__ = "contents"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    script: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    video_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relations (optional FK)
    topic_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    video_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("videos.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # 平台复盘口子：douyin / xiaohongshu
    platform: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # 发布正文
    tags: Mapped[Any] = mapped_column(JSON, nullable=True)  # ["AI", ...]
    # 与 platform_copy.*.match_key 对齐，便于按标题或其他键回流匹配
    match_key: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    external_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # 平台侧作品 ID（预留）

    # Publish & performance data
    publish_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    views: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    completion_rate: Mapped[float] = mapped_column(Float, default=0.0)  # 0-100 %

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    topic = relationship("Topic", backref="contents", lazy="select")
