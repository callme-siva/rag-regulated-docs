"""Hosted Claude adapter. Optional extra: `uv sync --extra claude`.

The key comes only from the environment (`ANTHROPIC_API_KEY`) and is never logged. In hosted mode
the passages leave the machine: the UI says so. The core never imports this module directly.
"""

import copy
import json
from typing import Any

from knowledgeops.providers.base import ChatMessage, ChatResult, ProviderError

DEFAULT_MODEL = "claude-opus-5-5"


def _closed(schema: dict[str, Any]) -> dict[str, Any]:
    """Structured outputs need `additionalProperties: false` on every object."""
    out = copy.deepcopy(schema)

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                node.setdefault("additionalProperties", False)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(out)
    return out


class ClaudeLLM:
    name = "claude"

    def __init__(self, model: str = "", api_key: str | None = None, client: Any = None) -> None:
        self.model = model or DEFAULT_MODEL
        if client is None:
            try:
                import anthropic  # type: ignore[import-not-found, unused-ignore]
            except ImportError as exc:  # pragma: no cover - depends on the optional extra
                raise ProviderError("install the extra: uv sync --extra claude") from exc
            client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self._client = client

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.0,  # not sent: current models reject sampling parameters
    ) -> ChatResult:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        body: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 16000,
            "messages": [
                {"role": m.role, "content": m.content} for m in messages if m.role != "system"
            ],
            # a policy decline is re-run on a fallback model chosen by the server
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }
        if system:
            body["system"] = system
        if json_schema is not None:
            body["output_config"] = {
                "format": {"type": "json_schema", "schema": _closed(json_schema)}
            }
        try:
            resp = self._client.beta.messages.create(**body)
        except Exception as exc:  # SDK errors: the caller abstains, nothing is retried here
            raise ProviderError(f"claude request failed: {type(exc).__name__}") from exc
        if getattr(resp, "stop_reason", None) == "refusal":
            raise ProviderError("claude declined the request")
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
        data: dict[str, Any] | None = None
        if json_schema is not None:
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ProviderError("claude returned invalid JSON for schema request") from exc
        usage = {
            "prompt_tokens": int(getattr(resp.usage, "input_tokens", 0)),
            "completion_tokens": int(getattr(resp.usage, "output_tokens", 0)),
        }
        return ChatResult(text=text, model=self.model, data=data, usage=usage)

    def health(self) -> bool:
        return self._client is not None
