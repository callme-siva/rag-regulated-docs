"""Every provider must pass the same contract. Ollama runs against a fake HTTP transport."""

import json
import math
from typing import Any

import httpx
import pytest

from knowledgeops.providers import ChatMessage, EmbeddingProvider, LLMProvider, ProviderError
from knowledgeops.providers.claude import ClaudeLLM
from knowledgeops.providers.mock import MockEmbedder, MockLLM
from knowledgeops.providers.ollama import OllamaEmbedder, OllamaLLM

SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array"},
        "abstain": {"type": "boolean"},
    },
    "required": ["answer", "citations", "abstain"],
}
DIM = 8


def _fake_ollama(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/version":
        return httpx.Response(200, json={"version": "test"})
    body: dict[str, Any] = json.loads(request.content)
    if request.url.path == "/api/chat":
        content = (
            json.dumps({"answer": "x", "citations": [], "abstain": True})
            if "format" in body
            else "plain text"
        )
        return httpx.Response(200, json={"message": {"content": content}, "eval_count": 3})
    if request.url.path == "/api/embed":
        return httpx.Response(200, json={"embeddings": [[0.1] * DIM for _ in body["input"]]})
    return httpx.Response(404)


def _client(handler: Any = _fake_ollama) -> httpx.Client:
    return httpx.Client(base_url="http://ollama.test", transport=httpx.MockTransport(handler))


class _FakeClaude:
    """Stands in for anthropic.Anthropic(); records each request body."""

    def __init__(self, text: str | None = None, stop: str = "end_turn") -> None:
        self.bodies: list[dict[str, Any]] = []
        self._text, self._stop = text, stop
        self.beta = self
        self.messages = self

    def create(self, **body: Any) -> Any:
        self.bodies.append(body)
        text = self._text
        if text is None:
            text = (
                json.dumps({"answer": "x", "citations": [], "abstain": True})
                if "output_config" in body
                else "plain text"
            )
        block = type("B", (), {"type": "text", "text": text})()
        usage = type("U", (), {"input_tokens": 5, "output_tokens": 3})()
        return type("R", (), {"content": [block], "stop_reason": self._stop, "usage": usage})()


def llms() -> list[LLMProvider]:
    return [
        MockLLM(),
        OllamaLLM("m", "http://ollama.test", client=_client()),
        ClaudeLLM(client=_FakeClaude()),
    ]


def embedders() -> list[EmbeddingProvider]:
    return [MockEmbedder(dim=DIM), OllamaEmbedder("e", "http://ollama.test", DIM, client=_client())]


@pytest.mark.parametrize("llm", llms(), ids=lambda p: p.name)
def test_llm_contract(llm: LLMProvider) -> None:
    assert isinstance(llm, LLMProvider)
    assert llm.health()
    msgs = [ChatMessage("user", "question?")]
    assert llm.chat(msgs).text
    structured = llm.chat(msgs, json_schema=SCHEMA)
    assert structured.data is not None
    assert set(SCHEMA["required"]) <= structured.data.keys()


@pytest.mark.parametrize("emb", embedders(), ids=lambda p: p.name)
def test_embedding_contract(emb: EmbeddingProvider) -> None:
    assert isinstance(emb, EmbeddingProvider)
    vecs = emb.embed(["a", "b"])
    assert len(vecs) == 2 and all(len(v) == emb.dim for v in vecs)
    assert emb.embed([]) == []


def test_mock_embedder_is_deterministic_and_normalised() -> None:
    e = MockEmbedder(dim=64)
    a1, a2, b = e.embed(["a", "a", "b"])
    assert a1 == a2 and a1 != b
    assert math.isclose(sum(x * x for x in a1), 1.0, rel_tol=1e-9)


def test_ollama_errors_become_provider_error() -> None:
    down = _client(lambda r: httpx.Response(500))
    with pytest.raises(ProviderError):
        OllamaLLM("m", "http://ollama.test", client=down).chat([ChatMessage("user", "q")])
    assert not OllamaLLM("m", "http://ollama.test", client=down).health()


def test_ollama_rejects_wrong_embedding_dim() -> None:
    with pytest.raises(ProviderError):
        OllamaEmbedder("e", "http://ollama.test", DIM + 1, client=_client()).embed(["a"])


def test_ollama_invalid_json_raises() -> None:
    bad = _client(lambda r: httpx.Response(200, json={"message": {"content": "not json"}}))
    with pytest.raises(ProviderError):
        OllamaLLM("m", "http://ollama.test", client=bad).chat(
            [ChatMessage("user", "q")], json_schema=SCHEMA
        )


def test_claude_request_shape_closes_schema_and_sends_no_sampling() -> None:
    fake = _FakeClaude()
    ClaudeLLM(client=fake).chat(
        [ChatMessage("system", "rules"), ChatMessage("user", "q")], json_schema=SCHEMA
    )
    body = fake.bodies[0]
    assert body["model"] == "claude-opus-5-5"
    assert body["system"] == "rules"
    assert [m["role"] for m in body["messages"]] == ["user"]
    assert body["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert "additionalProperties" not in SCHEMA  # the caller's schema is not mutated
    assert "temperature" not in body


def test_claude_refusal_and_bad_json_become_provider_error() -> None:
    with pytest.raises(ProviderError):
        ClaudeLLM(client=_FakeClaude(stop="refusal")).chat([ChatMessage("user", "q")])
    with pytest.raises(ProviderError):
        ClaudeLLM(client=_FakeClaude(text="not json")).chat(
            [ChatMessage("user", "q")], json_schema=SCHEMA
        )
