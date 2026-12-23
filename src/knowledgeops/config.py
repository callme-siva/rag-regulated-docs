"""Settings loaded from environment / .env. No API key is ever required."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RunMode(StrEnum):
    LOCAL = "local"  # Ollama on this machine; no data leaves the laptop
    HOSTED = "hosted"  # explicitly configured hosted provider
    MOCK = "mock"  # deterministic, for tests only
    REPLAY = "replay"  # recorded model replies for the demo questions


class AuthMode(StrEnum):
    DEMO = "demo"  # the user is a name without a password; local requests only
    GATEWAY = "gateway"  # a login gateway in front names the user and proves itself with a secret


MIN_GATEWAY_SECRET = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,  # an error text must never show a secret
    )

    run_mode: RunMode = RunMode.LOCAL
    ollama_host: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen3.5:4b"
    embedding_model: str = "bge-m3"
    embedding_dim: int = 1024

    hosted_provider: str = ""
    hosted_model: str = ""
    anthropic_api_key: SecretStr | None = None

    auth_mode: AuthMode = AuthMode.DEMO
    gateway_secret: SecretStr | None = None
    api_url: str = "http://127.0.0.1:8000"  # where the app finds the API

    database_url: str = "postgresql://app:app@127.0.0.1:5432/knowledgeops"
    log_level: str = "INFO"
    request_timeout_s: float = 120.0
    users_file: Path | None = None
    replay_file: Path = Path("evals/replay/demo_answers.json")

    @model_validator(mode="after")
    def gateway_needs_a_strong_secret(self) -> "Settings":
        """Refuse to start without a secret, instead of trusting anyone who can reach the API."""
        secret = self.gateway_secret.get_secret_value() if self.gateway_secret else ""
        if self.auth_mode is AuthMode.GATEWAY and len(secret) < MIN_GATEWAY_SECRET:
            raise ValueError(
                "AUTH_MODE=gateway needs a GATEWAY_SECRET of at least "
                f"{MIN_GATEWAY_SECRET} characters"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
