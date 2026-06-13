import pytest


# Configure pytest-asyncio to use auto mode
def pytest_configure(config):
    """Register custom markers and configure asyncio mode."""
    config.addinivalue_line("markers", "asyncio: mark test as async")


@pytest.fixture
def mock_db_session():
    """Provides a mock async database session for unit tests."""
    from unittest.mock import AsyncMock

    session = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    session.refresh = AsyncMock()
    return session
