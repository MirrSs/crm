from loguru import logger
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import AsyncSession

@asynccontextmanager
async def transaction(session: AsyncSession):
    """
    Async context manager to handle database transactions in SQLAlchemy.
    Commits the transaction if no exceptions occur; otherwise, rolls back.
    """
    try:
        yield
        await session.commit()
    except Exception as e:
        await session.rollback()
        logger.error(f"Transaction failed, rolled back due to: {str(e)}")
        raise
