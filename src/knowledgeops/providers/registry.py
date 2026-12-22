"""Choose providers from settings (ADR-0007). Hosted mode: Claude, embeddings stay local."""

from knowledgeops.config import RunMode, Settings, get_settings
from knowledgeops.providers.base import EmbeddingProvider, LLMProvider, ProviderError
from knowledgeops.providers.mock import MockEmbedder, MockLLM
from knowledgeops.providers.ollama import OllamaEmbedder, OllamaLLM


def build_providers(settings: Settings) -> tuple[LLMProvider, EmbeddingProvider]:
    if settings.run_mode is RunMode.MOCK:
        return MockLLM(), MockEmbedder(dim=settings.embedding_dim)
    if settings.run_mode is RunMode.REPLAY:
        from knowledgeops.providers.replay import ReplayLLM

        return ReplayLLM(settings.replay_file), OllamaEmbedder(
            settings.embedding_model,
            settings.ollama_host,
            settings.embedding_dim,
            settings.request_timeout_s,
        )
    if settings.run_mode is RunMode.LOCAL:
        llm = OllamaLLM(settings.llm_model, settings.ollama_host, settings.request_timeout_s)
        emb = OllamaEmbedder(
            settings.embedding_model,
            settings.ollama_host,
            settings.embedding_dim,
            settings.request_timeout_s,
        )
        return llm, emb
    if settings.hosted_provider == "claude":
        from knowledgeops.providers.claude import ClaudeLLM

        key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
        hosted = ClaudeLLM(settings.hosted_model, api_key=key)
        # embeddings stay local: only the question and passages go to the hosted model
        emb = OllamaEmbedder(
            settings.embedding_model,
            settings.ollama_host,
            settings.embedding_dim,
            settings.request_timeout_s,
        )
        return hosted, emb
    raise ProviderError(f"unknown hosted provider: {settings.hosted_provider!r}")


def get_llm(settings: Settings | None = None) -> LLMProvider:
    settings = settings or get_settings()
    llm, _ = build_providers(settings)
    return llm


def get_embedder(settings: Settings | None = None) -> EmbeddingProvider:
    settings = settings or get_settings()
    _, emb = build_providers(settings)
    return emb
