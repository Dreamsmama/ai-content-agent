from datetime import datetime
from sqlalchemy import Integer, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


class Script(Base):
    __tablename__ = "scripts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    topic_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    short_script: Mapped[str] = mapped_column(Text, nullable=True)    # ~30s
    medium_script: Mapped[str] = mapped_column(Text, nullable=True)   # ~60s
    long_script: Mapped[str] = mapped_column(Text, nullable=True)     # ~3min
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    topic = relationship("Topic", backref="scripts", lazy="select")
