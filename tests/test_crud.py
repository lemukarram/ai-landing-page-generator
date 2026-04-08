import pytest
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from database import Base
import crud
import models

# Use an in-memory SQLite database for testing
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="function")
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async with async_session() as session:
        yield session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest.mark.asyncio
async def test_create_get_session(db_session):
    session_id = 999
    title = "Test Session"
    
    # Test Create
    new_session = await crud.create_session(db_session, session_id=session_id, title=title)
    assert new_session.id == session_id
    assert new_session.title == title
    
    # Test Get
    fetched_session = await crud.get_session(db_session, session_id)
    assert fetched_session is not None
    assert fetched_session.title == title

@pytest.mark.asyncio
async def test_create_message_history(db_session):
    session_id = 123
    await crud.create_session(db_session, session_id=session_id, title="History Test")
    
    # Add messages
    await crud.create_message(db_session, session_id, "user", {"text": "Hello"})
    await crud.create_message(db_session, session_id, "agent", {"thought": "Thinking..."})
    
    # Check history
    history = await crud.get_message_history(db_session, session_id)
    assert len(history) == 2
    assert history[0].role == "user"
    assert history[1].role == "agent"
    assert history[0].content["text"] == "Hello"
