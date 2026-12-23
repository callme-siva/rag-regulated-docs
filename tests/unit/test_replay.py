"""Replay mode: a recorded question replays; an unrecorded one is refused."""

import json
from pathlib import Path

import pytest

from knowledgeops.providers import ChatMessage, ProviderError
from knowledgeops.providers.mock import MockLLM
from knowledgeops.providers.replay import RecordingLLM, ReplayLLM, prompt_key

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


def _prompt(*chunk_ids: str, question: str = "Who approves?") -> list[ChatMessage]:
    passages = "\n\n".join(
        f'<passage chunk_id="{c}" label="SYNTHETIC">\ntext of {c}\n</passage>' for c in chunk_ids
    )
    return [ChatMessage("system", "s"), ChatMessage("user", f"{question}\n\n{passages}")]


def test_a_recording_survives_other_low_ranked_passages_but_needs_its_own(tmp_path: Path) -> None:
    f = tmp_path / "rec.json"
    rec = {
        "text": "t",
        "data": {"claims": [{"text": "t", "chunk_ids": ["A#1"]}], "missing": ""},
        "model": "m",
        "recorded_on": "2026-10-30",
    }
    f.write_text(json.dumps({prompt_key(_prompt("A#1", "B#1"), SCHEMA): rec}))
    replay = ReplayLLM(f)
    assert replay.chat(_prompt("C#9", "A#1"), json_schema=SCHEMA).data == rec["data"]
    with pytest.raises(ProviderError, match="not found"):
        replay.chat(_prompt("B#1", "C#9"), json_schema=SCHEMA)
    with pytest.raises(ProviderError, match="no recorded answer"):
        replay.chat(_prompt("A#1", question="Who pays?"), json_schema=SCHEMA)
