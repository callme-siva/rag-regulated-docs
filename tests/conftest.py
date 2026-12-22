import pytest

from knowledgeops.config import RunMode, Settings


@pytest.fixture
def mock_settings() -> Settings:
    return Settings(run_mode=RunMode.MOCK, database_url="postgresql://x:x@127.0.0.1:1/none")
