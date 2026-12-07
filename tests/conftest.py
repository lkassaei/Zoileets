"""
Shared fixtures for all test files in this folder.
pytest finds this file automatically, so test files
never need to import from it.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base

@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    TestingSessionLocal = sessionmaker(bind=engine)

    Base.metadata.create_all(engine)

    with TestingSessionLocal() as test_session:
        yield test_session

    engine.dispose()

