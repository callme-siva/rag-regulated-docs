"""Ollama adapters over its HTTP API (local, default run mode)."""

import json
from typing import Any

import httpx

from knowledgeops.providers.base import ChatMessage, ChatResult, ProviderError


class _OllamaClient:
    def __init__(self, host: str, timeout_s: float, client: httpx.Client | None = None) -> None:
        self._http = client or httpx.Client(base_url=host, timeout=timeout_s)

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            resp = self._http.post(path, json=body)
            resp.raise_for_status()
            result: dict[str, Any] = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"ollama {path} failed: {exc}") from exc
        return result

    def health(self) -> bool:
        try:
            return self._http.get("/api/version", timeout=3.0).status_code == 200
        except httpx.HTTPError:
            return False


class OllamaLLM:
    name = "ollama"

    def __init__(
        self,
        model: str,
        host: str,
        timeout_s: float = 120.0,
        num_ctx: int = 4096,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._num_ctx = num_ctx
        self._client = _OllamaClient(host, timeout_s, client)

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.0,
    ) -> ChatResult:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "think": False,
            "options": {"temperature": temperature, "seed": 7, "num_ctx": self._num_ctx},
        }
        if json_schema is not None:
            body["format"] = json_schema
        raw = self._client.post("/api/chat", body)
        text = raw.get("message", {}).get("content", "")
        data: dict[str, Any] | None = None
        if json_schema is not None:
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ProviderError("ollama returned invalid JSON for schema request") from exc
        usage = {
            "prompt_tokens": int(raw.get("prompt_eval_count", 0)),
            "completion_tokens": int(raw.get("eval_count", 0)),
        }
        return ChatResult(text=text, model=self.model, data=data, usage=usage)

    def health(self) -> bool:
        return self._client.health()


class OllamaEmbedder:
    name = "ollama"

    def __init__(
        self,
        model: str,
        host: str,
        dim: int,
        timeout_s: float = 120.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self.dim = dim
        self._client = _OllamaClient(host, timeout_s, client)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        raw = self._client.post("/api/embed", {"model": self.model, "input": texts})
        vectors: list[list[float]] = raw.get("embeddings", [])
        if len(vectors) != len(texts) or any(len(v) != self.dim for v in vectors):
            raise ProviderError(f"ollama embed returned unexpected shape (expected dim {self.dim})")
        return vectors

    def health(self) -> bool:
        return self._client.health()
