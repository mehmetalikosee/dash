"""Create new tables without dropping existing data."""
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from src.core.config import settings
from src.repository.models import Base

async def main():
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("New tables created successfully.")

if __name__ == "__main__":
    asyncio.run(main())
