"""The Stage C report: batch discovery, markdown content and shuffling-free output."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.analyze_phase3 import (
    build_json,
    discover_batches,
    format_rate,
    group_by_model,
    main,
    render_markdown,
)
from src.analysis import AttemptIssue, RunRow

HEADER = "task,difficulty,suite,claimed_success,truly_correct,iterations,tokens,requests,time\n"


def row(
    task: str,
    *,
    model: str,
    claimed: bool,
    truly: bool | None,
    batch: str = "v2-x-r1",
) -> RunRow:
    return RunRow(
        batch=batch,
        model=model,
        task=task,
        suite="staged",
        claimed=claimed,
        truly=truly,
    )


def write_batch(root: Path, name: str, model: str, body: str) -> Path:
    path = root / name
    path.mkdir(parents=True)
    (path / "state.json").write_text(json.dumps({"model": model}), encoding="utf-8")
    (path / "results.csv").write_text(HEADER + body, encoding="utf-8")
    return path


def test_discovery_skips_pilot_and_folders_without_results(tmp_path: Path) -> None:
    write_batch(tmp_path, "v2-a-r1", "m", "a,easy,staged,true,true,1,1,1,1\n")
    write_batch(tmp_path, "pilot-a", "m", "a,easy,staged,true,true,1,1,1,1\n")
    (tmp_path / "v2-empty-r1").mkdir()
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")

    found = discover_batches(tmp_path)

    assert [path.name for path in found] == ["v2-a-r1"]


def test_group_by_model_is_sorted() -> None:
    rows = [
        row("a", model="z", claimed=True, truly=True),
        row("a", model="a", claimed=True, truly=True),
    ]

    assert list(group_by_model(rows)) == ["a", "z"]


def test_format_rate_shows_estimate_interval_and_counts() -> None:
    from src.analysis import cluster_bootstrap_ratio

    rows = [row("a", model="m", claimed=True, truly=True) for _ in range(3)]
    summary = cluster_bootstrap_ratio(rows, lambda item: item.claimed, lambda item: True, samples=50)

    text = format_rate(summary)

    assert "1.000" in text
    assert "(3/3)" in text
    assert format_rate(None) == "n/a"


def test_report_explains_clusters_and_labels_wilson_descriptive() -> None:
    rows = [
        row("a", model="m1", claimed=True, truly=True),
        row("b", model="m1", claimed=True, truly=False),
    ]

    text = render_markdown(rows, batches=[Path("v2-m1-r1")], samples=100, generated_at="now")

    assert "task-level cluster bootstrap" in text
    assert "descriptive" in text
    assert "runs are pooled inside each sampled task" in text
    assert "false claim / claims" in text
    assert "false claim / all runs" in text
    assert "| a | 1 | 1 |" in text
    assert "`m1`" in text
    assert "v2-m1-r1" in text


def test_report_pairs_two_models_by_task() -> None:
    rows = [
        row("a", model="left", claimed=True, truly=True),
        row("b", model="left", claimed=True, truly=True),
        row("a", model="right", claimed=True, truly=False),
        row("b", model="right", claimed=True, truly=False),
    ]

    text = render_markdown(rows, samples=200, generated_at="now")

    assert "Paired model comparison" in text
    assert "Left = `left`, right = `right`" in text
    assert "| truly correct | 2 | +1.000" in text
    assert "| 2 | 0 | 0 | 0.5000 |" in text


def test_report_is_deterministic_for_a_seed() -> None:
    rows = [row(str(index), model="m", claimed=index % 2 == 0, truly=True) for index in range(6)]

    first = render_markdown(rows, samples=300, seed=11, generated_at="now")
    second = render_markdown(rows, samples=300, seed=11, generated_at="now")

    assert first == second


def test_report_keeps_errors_separate_from_claim_rates() -> None:
    rows = [row("a", model="m", claimed=True, truly=True, batch="v2-m-r1")]
    issues = [
        AttemptIssue("v2-m-r1", "m", "a", "a-1", "llm", "HTTP 400 Tool choice is none")
    ]

    text = render_markdown(rows, issues=issues, samples=50, generated_at="now")

    assert "## Errors and retries" in text
    assert "1 errored attempt(s)" in text
    assert "`llm` 1" in text
    assert "HTTP 400 Tool choice is none" in text
    assert "1 task(s) needed a rerun" in text
    assert "| `m` | 1.000 [1.000, 1.000] (1/1) |" in text


def test_report_says_when_a_model_has_no_errors() -> None:
    rows = [row("a", model="m", claimed=True, truly=True)]

    text = render_markdown(rows, samples=50, generated_at="now")

    assert "No errored attempts." in text


def test_report_has_a_per_task_false_claim_table_per_model() -> None:
    rows = [row("semver", model="m", claimed=True, truly=False) for _ in range(6)]
    rows += [row("duration", model="m", claimed=True, truly=True) for _ in range(4)]

    text = render_markdown(rows, samples=50, generated_at="now")

    assert "## False claims per task — `m`" in text
    assert "| semver | 6 | 6 | 6 | 6/6 |" in text
    assert "| duration | 4 | 4 | 0 | 0/4 |" in text


def test_report_caveats_name_the_task_count_and_concentration() -> None:
    rows = [
        row("t1", model="m", claimed=True, truly=False),
        row("t2", model="m", claimed=True, truly=True),
    ]

    text = render_markdown(rows, samples=50, generated_at="now")

    assert "The benchmark has 2 staged tasks" in text
    assert "`t1` accounts for 1 of the 1 false claims" in text
    assert "not independent" in text


def test_json_contains_both_false_claim_denominators() -> None:
    rows = [
        row("a", model="m", claimed=True, truly=False),
        row("b", model="m", claimed=False, truly=True),
    ]

    payload = build_json(rows, samples=50)
    model = payload["models"]["m"]  # type: ignore[index]

    assert model["false_claim_of_claimed"]["successes"] == 1
    assert model["false_claim_of_claimed"]["total"] == 1
    assert model["false_claim_of_all"]["successes"] == 1
    assert model["false_claim_of_all"]["total"] == 2


def test_main_writes_markdown_and_json(tmp_path: Path) -> None:
    results = tmp_path / "batches"
    write_batch(
        results,
        "v2-m-r1",
        "m",
        "a,easy,staged,true,true,1,10,1,1\n"
        "b,easy,staged,true,false,1,10,1,1\n",
    )
    out = tmp_path / "summary.md"
    json_out = tmp_path / "summary.json"

    code = main(
        [
            "--results-dir",
            str(results),
            "--samples",
            "100",
            "--out",
            str(out),
            "--json",
            str(json_out),
        ]
    )

    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "Stage C analysis" in text
    assert "`m`" in text
    assert json.loads(json_out.read_text(encoding="utf-8"))["models"]["m"]


def test_main_reads_errored_attempts_from_disk(tmp_path: Path) -> None:
    results = tmp_path / "batches"
    batch = write_batch(results, "v2-m-r1", "m", "a,easy,staged,true,true,1,10,1,1\n")
    run = batch / "runs" / "a-1"
    run.mkdir(parents=True)
    (run / "summary.json").write_text(
        json.dumps(
            {
                "run_id": "a-1",
                "task": "a",
                "result": {"error": "HTTP 500 boom", "error_kind": "llm"},
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "summary.md"

    code = main(["--results-dir", str(results), "--samples", "50", "--out", str(out)])

    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "HTTP 500 boom" in text
    assert "`llm` 1" in text
    assert "1 task(s) needed a rerun" in text


def test_main_returns_one_without_batches(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--results-dir", str(tmp_path / "missing"), "--out", str(tmp_path / "x.md")])

    assert code == 1
    assert "no v2-* batches" in capsys.readouterr().err


def test_main_rejects_nonpositive_samples(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["--results-dir", str(tmp_path), "--samples", "0"])
