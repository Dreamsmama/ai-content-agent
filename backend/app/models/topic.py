import enum
from datetime import datetime
from sqlalchemy import String, Text, Float, Boolean, Enum, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import Base


class TopicStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    used = "used"


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    hook: Mapped[str] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=True)
    target_audience: Mapped[str] = mapped_column(String(200), nullable=True)
    hot_score: Mapped[float] = mapped_column(Float, default=0.0)
    business_value: Mapped[str] = mapped_column(Text, nullable=True)
    business_value_score: Mapped[float] = mapped_column(Float, default=0.0)
    recommended_angle: Mapped[str] = mapped_column(Text, nullable=True)
    # 评分
    personal_fit: Mapped[float] = mapped_column(Float, default=0.0)   # 人设契合度
    story_score: Mapped[float] = mapped_column(Float, default=0.0)    # 故事性（兼容旧数据）
    why_me: Mapped[str] = mapped_column(Text, nullable=True)          # 为什么适合恩瑞讲
    why_stop: Mapped[str] = mapped_column(Text, nullable=True)        # 为什么用户会停留（兼容）
    story_angle: Mapped[str] = mapped_column(Text, nullable=True)     # 实践切入点（兼容）
    # 真实性校验
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    risk_check: Mapped[str] = mapped_column(Text, nullable=True)

    status: Mapped[TopicStatus] = mapped_column(
        Enum(TopicStatus), default=TopicStatus.pending
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
