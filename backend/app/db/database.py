"""
KisanAI — Database Connection and Session Management
SQLite for local dev, Postgres in Docker. The schema is managed by Alembic (backend/migrations/).
"""

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import BACKEND_DIR, settings

# SQLite needs connect_args for async
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    connect_args=connect_args,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


async def get_db() -> AsyncSession:
    """Dependency: yields an async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


def _add_missing_columns(conn):
    """Bring a database made before migrations existed up to the baseline:
    add any nullable column the models have and the database lacks."""
    inspector = inspect(conn)
    for table in Base.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        present = {c["name"] for c in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name not in present and column.nullable:
                col_type = column.type.compile(conn.dialect)
                conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN "{column.name}" {col_type}'))


def _migrate(conn):
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["connection"] = conn
    inspector = inspect(conn)
    if inspector.has_table("diseases") and not inspector.has_table("alembic_version"):
        # Made by the old create_all setup: top it up and mark it as the baseline.
        _add_missing_columns(conn)
        command.stamp(cfg, "0001")
    command.upgrade(cfg, "head")


async def init_db():
    """Apply any database migrations that have not run yet."""
    async with engine.begin() as conn:
        await conn.run_sync(_migrate)
