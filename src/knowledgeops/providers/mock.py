"""Deterministic providers for tests. Never used for evaluation results."""

import hashlib
import json
import math
from typing import Any

from knowledgeops.providers.base import ChatMessage, ChatResult


class MockLLM:
    name = "mock"

    def __init__(self, model: str = "mock-llm") -> None:
        self.model = model

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.0,
    ) -> ChatResult:
        last = messages[-1].content if messages else ""
        if json_schema is not None:
            data: dict[str, Any] = {
                "answer": f"mock: {last[:80]}",
                "citations": [],
                "abstain": False,
            }
            return ChatResult(text=json.dumps(data), model=self.model, data=data)
        return ChatResult(text=f"mock: {last[:80]}", model=self.model)

    def health(self) -> bool:
        return True


class MockEmbedder:
    """Hash-based unit vectors: same text gives the same vector, different texts differ."""

    name = "mock"

    def __init__(self, dim: int = 1024, model: str = "mock-embed") -> None:
        self.dim = dim
        self.model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def _vector(self, text: str) -> list[float]:
        out: list[float] = []
        counter = 0
        while len(out) < self.dim:
            digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
            out.extend((b - 127.5) / 127.5 for b in digest)
            counter += 1
        vec = out[: self.dim]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def health(self) -> bool:
        return True
