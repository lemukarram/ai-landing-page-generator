import os
import sys
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from dotenv import load_dotenv

# Load from .env file explicitly
load_dotenv(os.path.join(os.getcwd(), ".env"))

DATABASE_URL = os.getenv("DATABASE_URL")

# Fallback construction if for some reason env is not picking up the full URL
if not DATABASE_URL:
    db_user = os.getenv("POSTGRES_USER", "postgres")
    db_pass = os.getenv("POSTGRES_PASSWORD", "postgres")
    db_name = os.getenv("POSTGRES_DB", "sitebuilder")
    db_host = os.getenv("POSTGRES_HOST", "db")
    DATABASE_URL = f"postgresql+asyncpg://{db_user}:{db_pass}@{db_host}:5432/{db_name}"

print(f"DEBUG: Using DATABASE_URL: {DATABASE_URL}", file=sys.stderr)

engine = create_async_engine(DATABASE_URL, echo=True)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

Base = declarative_base()

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
