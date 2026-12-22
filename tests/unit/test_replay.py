"""Replay mode: a recording replays exactly; an unrecorded prompt is refused."""

from pathlib import Path

import pytest

from knowledgeops.providers import ChatMessage, ProviderError
from knowledgeops.providers.mock import MockLLM
from knowledgeops.providers.replay import RecordingLLM, ReplayLLM

MSGS = [ChatMessage("system", "s"), ChatMessage("user", "q")]
SCHEMA = {"type": "object", "properties": {"claims": {"type": "array"}}, "required": ["claims"]}


def test_recorded_reply_replays_with_its_label(tmp_path: Path) -> None:
    f = tmp_path / "rec.json"
    live = RecordingLLM(MockLLM(), f).chat(MSGS, json_schema=SCHEMA)
    replay = ReplayLLM(f)
    got = replay.chat(MSGS, json_schema=SCHEMA)
    assert (got.text, got.data) == (live.text, live.data)
    assert replay.model.startswith("Recorded answer (") and live.model in replay.model


def test_unrecorded_prompt_is_refused_not_invented(tmp_path: Path) -> None:
    f = tmp_path / "rec.json"
    RecordingLLM(MockLLM(), f).chat(MSGS, json_schema=SCHEMA)
    with pytest.raises(ProviderError):
        ReplayLLM(f).chat([ChatMessage("user", "another question")], json_schema=SCHEMA)
    assert not ReplayLLM(tmp_path / "missing.json").health()
