"""Settings loaded from environment / .env. No API key is ever required."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class RunMode(StrEnum):
    LOCAL = "local"  # Ollama on this machine; no data leaves the laptop
    HOSTED = "hosted"  # explicitly configured hosted provider
    MOCK = "mock"  # deterministic, for tests only
    REPLAY = "replay"  # recorded model replies for the demo questions


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    run_mode: RunMode = RunMode.LOCAL
    ollama_host: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen3.5:4b"
    embedding_model: str = "bge-m3"
    embedding_dim: int = 1024

    hosted_provider: str = ""
    hosted_model: str = ""
    anthropic_api_key: SecretStr | None = None

    database_url: str = "postgresql://app:app@127.0.0.1:5432/knowledgeops"
    log_level: str = "INFO"
    request_timeout_s: float = 120.0
    users_file: Path | None = None
    replay_file: Path = Path("evals/replay/demo_answers.json")


@lru_cache
def get_settings() -> Settings:
    return Settings()
