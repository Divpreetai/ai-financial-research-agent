from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# Create async database engine
engine = create_async_engine(
    settings.SQLALCHEMY_DATABASE_URI,
    echo=False,
    future=True,
)

# Session maker for generating database sessions
SessionLocal = async_sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


# Base class for SQLAlchemy Models
class Base(DeclarativeBase):
    pass


# Database initializer
async def init_db() -> None:
    async with engine.begin() as conn:
        # Create vector extension if it doesn't exist (pgvector)
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        # Create all tables defined in models.py
        await conn.run_sync(Base.metadata.create_all)
