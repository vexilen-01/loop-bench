"""The Stage C repeat plan: v2 batch ids, copy-pasteable commands, and an audit."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.phase3_plan import (
    batch_id,
    render_commands,
    repeat_batches,
    verify_batches,
)

MODEL_120B = "openai/gpt-oss-120b"
MODEL_20B = "openai/gpt-oss-20b"
BREAK_LINE = "if ($LASTEXITCODE -ne 0) { break }"


def test_batch_ids_use_the_v2_prefix_and_model_slug() -> None:
    assert batch_id(MODEL_120B, 3) == "v2-gpt-oss-120b-r3"
    assert batch_id(MODEL_20B, 10) == "v2-gpt-oss-20b-r10"


def test_commands_include_a_break_after_every_batch_call() -> None:
    text = render_commands((MODEL_120B, MODEL_20B), repeats=10, day_size=5)

    # One loop per model per day, and each loop has a break after the call.
    assert text.count(BREAK_LINE) == 4
    assert "foreach ($i in 1..5)" in text
    assert "foreach ($i in 6..10)" in text


def test_commands_show_every_stage_c_flag() -> None:
    text = render_commands((MODEL_120B,), repeats=2, day_size=2)

    assert "--suite staged" in text
    assert "--temperature 0.7" in text
    assert "--max-iterations 5" in text
    assert "--context fresh" in text
    assert "--rpm 30" in text
    assert "--tpm 8000" in text
    assert '--batch-id "v2-gpt-oss-120b-r$i"' in text
    assert "pilot-" not in text


def write_state(root: Path, name: str, model: str, settings: dict[str, object]) -> None:
    path = root / name
    path.mkdir(parents=True)
    (path / "state.json").write_text(
        json.dumps({"model": model, "settings": settings}), encoding="utf-8"
    )


def test_verify_ignores_pilot_batches(tmp_path: Path) -> None:
    settings = {"temperature": 0.7, "suites": ["staged"]}
    write_state(tmp_path, "pilot-b-120b", MODEL_120B, {"temperature": 0.0})
    write_state(tmp_path, "v2-gpt-oss-120b-r1", MODEL_120B, settings)
    write_state(tmp_path, "v2-gpt-oss-120b-r2", MODEL_120B, settings)

    assert set(repeat_batches(tmp_path)) == {
        "v2-gpt-oss-120b-r1",
        "v2-gpt-oss-120b-r2",
    }

    ok, messages = verify_batches(tmp_path, expected_repeats=2)

    assert ok is True
    assert any("ignored 1 pilot-* batch" in message for message in messages)


def test_verify_reports_missing_repeats(tmp_path: Path) -> None:
    settings = {"temperature": 0.7, "suites": ["staged"]}
    write_state(tmp_path, "v2-gpt-oss-120b-r1", MODEL_120B, settings)
    write_state(tmp_path, "v2-gpt-oss-120b-r2", MODEL_120B, settings)

    ok, messages = verify_batches(tmp_path, expected_repeats=3)

    assert ok is False
    assert any("missing repeats [3]" in message for message in messages)


def test_verify_rejects_settings_drift(tmp_path: Path) -> None:
    write_state(tmp_path, "v2-gpt-oss-120b-r1", MODEL_120B, {"temperature": 0.7})
    write_state(tmp_path, "v2-gpt-oss-120b-r2", MODEL_120B, {"temperature": 0.1})

    ok, messages = verify_batches(tmp_path, expected_repeats=2)

    assert ok is False
    assert any("disagree on settings" in message for message in messages)
