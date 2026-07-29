from .base import Base, engine
from .migrate import migrate_schema


async def init_db() -> None:
    """Create all tables on startup (dev mode). Use Alembic for production."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await migrate_schema()
