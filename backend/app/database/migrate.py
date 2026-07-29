"""轻量 schema 迁移 — 为已有数据库补充新增字段。"""
from __future__ import annotations

import logging

from sqlalchemy import text

from .base import engine

logger = logging.getLogger(__name__)

_MIGRATION_STATEMENTS = [
    "ALTER TABLE topics ADD COLUMN IF NOT EXISTS business_value_score DOUBLE PRECISION DEFAULT 0",
    "ALTER TABLE topics ADD COLUMN IF NOT EXISTS needs_review BOOLEAN DEFAULT FALSE",
    "ALTER TABLE topics ADD COLUMN IF NOT EXISTS risk_check TEXT",
    "ALTER TABLE topics ALTER COLUMN reason DROP NOT NULL",
    # videos — 短视频生产流水线字段
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS original_script TEXT",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS topic VARCHAR(500)",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS asr_segments JSONB",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS aligned_script TEXT",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS subtitle_srt TEXT",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS subtitle_ass TEXT",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS keywords JSONB",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover_suggestions JSONB",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover_image_path VARCHAR(1000)",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover_title VARCHAR(500)",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover_main_text VARCHAR(200)",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS cover_subtitle VARCHAR(200)",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS produced_path VARCHAR(1000)",
    "ALTER TABLE videos ADD COLUMN IF NOT EXISTS platform_copy JSONB",
    # contents — 多平台发布复盘口子
    "ALTER TABLE contents ADD COLUMN IF NOT EXISTS platform VARCHAR(50)",
    "ALTER TABLE contents ADD COLUMN IF NOT EXISTS body TEXT",
    "ALTER TABLE contents ADD COLUMN IF NOT EXISTS tags JSONB",
    "ALTER TABLE contents ADD COLUMN IF NOT EXISTS match_key VARCHAR(200)",
    "ALTER TABLE contents ADD COLUMN IF NOT EXISTS external_id VARCHAR(200)",
]


async def migrate_schema() -> None:
    """在应用启动时执行，幂等安全。"""
    async with engine.begin() as conn:
        for stmt in _MIGRATION_STATEMENTS:
            await conn.execute(text(stmt))
    logger.info("Database schema migration completed")
