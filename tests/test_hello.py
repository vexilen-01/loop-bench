from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from src.hello import append_jsonl, build_record


class StubClient:
    settings = SimpleNamespace(
        provider="gemini",
        daily_request_cap=200,
        daily_token_cap=100_000,
        model="gemini-test",
    )
    backend = SimpleNamespace(name="openai-compatible")
    tracker = SimpleNamespace(
        usage=lambda provider: SimpleNamespace(requests=4, total_tokens=99)
    )


def test_append_jsonl_adds_one_line_per_call(tmp_path: Path) -> None:
    log = tmp_path / "nested" / "phase0.jsonl"

    append_jsonl(log, {"a": 1})
    append_jsonl(log, {"a": 2})

    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert [json.loads(line)["a"] for line in lines] == [1, 2]


def test_record_has_the_documented_fields() -> None:
    response = SimpleNamespace(
        model="gemini-test",
        text="ok",
        prompt_tokens=3,
        completion_tokens=1,
        total_tokens=4,
        latency_s=0.1234,
        attempts=1,
    )

    record = build_record(StubClient(), "hello", response)

    assert record["provider"] == "gemini"
    assert record["backend"] == "openai-compatible"
    assert record["model"] == "gemini-test"
    assert record["total_tokens"] == 4
    assert record["latency_s"] == 0.123
    assert record["requests_today"] == 4
    assert record["daily_request_cap"] == 200
    assert record["tokens_today"] == 99
    assert record["daily_token_cap"] == 100_000
