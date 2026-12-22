"""Replay mode: recorded model outputs for the demo questions.

Only the model's reply is recorded. Retrieval, citation checks and every guard still run for real
on replay, so a recording can't show anything the code would now reject. A prompt that was not
recorded raises ProviderError (the API then abstains); nothing is made up.
"""

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

from knowledgeops.providers.base import ChatMessage, ChatResult, LLMProvider, ProviderError


def prompt_key(messages: list[ChatMessage], json_schema: dict[str, Any] | None) -> str:
    raw = json.dumps(
        {"m": [[m.role, m.content] for m in messages], "s": json_schema}, sort_keys=True
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ReplayLLM:
    name = "replay"

    def __init__(self, path: Path) -> None:
        self._path = path
        self._store: dict[str, Any] = (
            json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        )
        labels = sorted({f"{r['recorded_on']}, {r['model']}" for r in self._store.values()})
        self.model = f"Recorded answer ({'; '.join(labels) or 'none recorded'})"

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.0,
    ) -> ChatResult:
        rec = self._store.get(prompt_key(messages, json_schema))
        if rec is None:
            raise ProviderError("no recorded answer for this question (replay mode)")
        return ChatResult(
            text=rec["text"],
            model=self.model,
            data=rec["data"],
        )

    def health(self) -> bool:
        return bool(self._store)


class RecordingLLM:
    """Wraps a live model and saves each reply for replay."""

    name = "recording"

    def __init__(self, inner: LLMProvider, path: Path) -> None:
        self._inner, self._path = inner, path
        self.model = inner.model

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.0,
    ) -> ChatResult:
        res = self._inner.chat(messages, json_schema=json_schema, temperature=temperature)
        store = json.loads(self._path.read_text(encoding="utf-8")) if self._path.exists() else {}
        store[prompt_key(messages, json_schema)] = {
            "text": res.text,
            "data": res.data,
            "model": res.model,
            "recorded_on": date.today().isoformat(),
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(store, indent=1, sort_keys=True), encoding="utf-8")
        return res

    def health(self) -> bool:
        return self._inner.health()
