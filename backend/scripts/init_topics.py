#!/usr/bin/env python3
"""
初始化选题数据脚本。

功能：
1. 迁移 topics 表新增字段（如不存在）
2. 清理历史 topics / scripts 数据（先删子表 scripts，再删主表 topics）
3. 使用新的 Creator Profile 和 Topic Agent 重新生成测试选题

用法（在 backend 目录下）：
    python -m scripts.init_topics
    python -m scripts.init_topics --count 10
    python -m scripts.init_topics --skip-clean   # 仅生成，不清理历史数据
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# 确保 backend 根目录在 Python 路径中
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import delete

from app.database.base import AsyncSessionLocal
from app.database.init_db import init_db
from app.models.script import Script
from app.models.topic import Topic
from app.agents.topic_agent import run_topic_agent


async def clean_history_data() -> tuple[int, int]:
    """先删 scripts，再删 topics。返回 (scripts_deleted, topics_deleted)。"""
    async with AsyncSessionLocal() as db:
        scripts_result = await db.execute(delete(Script))
        topics_result = await db.execute(delete(Topic))
        await db.commit()
        scripts_count = scripts_result.rowcount or 0
        topics_count = topics_result.rowcount or 0
    print(f"✓ 已清理 scripts: {scripts_count} 条, topics: {topics_count} 条")
    return scripts_count, topics_count


async def generate_topics(count: int) -> list[Topic]:
    """使用 Topic Agent 生成并保存选题。"""
    creates = await run_topic_agent(count=count)
    topics = [Topic(**tc.model_dump()) for tc in creates]
    async with AsyncSessionLocal() as db:
        db.add_all(topics)
        await db.commit()
        for t in topics:
            await db.refresh(t)
    return topics


async def main(count: int, skip_clean: bool) -> None:
    print("=== 选题数据初始化 ===\n")

    await init_db()
    print("✓ 数据库 schema 迁移完成")

    if not skip_clean:
        await clean_history_data()
    else:
        print("⊘ 跳过历史数据清理（--skip-clean）")

    print(f"\n正在生成 {count} 个选题...")
    topics = await generate_topics(count)

    review_count = sum(1 for t in topics if t.needs_review)
    print(f"\n✓ 成功生成 {len(topics)} 个选题（{review_count} 个需人工审核）\n")

    for i, t in enumerate(topics, 1):
        flag = " ⚠️ 需审核" if t.needs_review else ""
        print(f"{i}. {t.title}{flag}")
        print(f"   why_me: {t.why_me}")
        print(f"   risk_check: {t.risk_check}")
        print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="清理历史选题并重新生成测试数据")
    parser.add_argument("--count", type=int, default=10, help="生成选题数量（默认 10）")
    parser.add_argument(
        "--skip-clean",
        action="store_true",
        help="跳过清理历史数据，仅追加生成",
    )
    args = parser.parse_args()
    asyncio.run(main(count=args.count, skip_clean=args.skip_clean))
