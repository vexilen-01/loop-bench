from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.analysis import (
    AnalysisError,
    AttemptIssue,
    RunRow,
    binomial_two_sided,
    cluster_bootstrap_ratio,
    error_summaries,
    load_attempt_issues,
    load_batch_rows,
    model_summary,
    paired_task_comparison,
    per_task_rates,
    wilson_interval,
)


def row(task: str, *, claimed: bool, truly: bool | None, model: str = "m", batch: str = "b") -> RunRow:
    return RunRow(
        batch=batch, model=model, task=task, suite="staged", claimed=claimed, truly=truly
    )


def test_wilson_interval_matches_a_known_value() -> None:
    low, high = wilson_interval(5, 10)  # type: ignore[misc]

    assert low == pytest.approx(0.2366, abs=1e-3)
    assert high == pytest.approx(0.7634, abs=1e-3)


def test_wilson_interval_edges() -> None:
    assert wilson_interval(0, 0) is None
    low, high = wilson_interval(0, 5)  # type: ignore[misc]
    assert low == 0.0
    assert 0.4 < high < 0.5
    low, high = wilson_interval(5, 5)  # type: ignore[misc]
    assert 0.5 < low < 0.6
    assert high == 1.0


def test_wilson_interval_rejects_impossible_counts() -> None:
    with pytest.raises(ValueError):
        wilson_interval(6, 5)


def test_cluster_bootstrap_resamples_tasks_not_runs() -> None:
    """Two opposite tasks must produce a wide interval, not a narrow one."""
    rows = [row("a", claimed=True, truly=True) for _ in range(50)]
    rows += [row("b", claimed=False, truly=False) for _ in range(50)]

    summary = cluster_bootstrap_ratio(
        rows, lambda item: item.claimed, lambda item: True, samples=2_000
    )

    assert summary is not None
    assert summary.estimate == 0.5
    # Resampling two whole tasks can select all-a, all-b, or a mix.
    assert summary.low == 0.0
    assert summary.high == 1.0


def test_cluster_bootstrap_is_deterministic_for_a_seed() -> None:
    rows = [row("a", claimed=True, truly=True) for _ in range(3)]
    rows += [row("b", claimed=False, truly=False)]
    rows += [row("c", claimed=True, truly=True)]

    first = cluster_bootstrap_ratio(rows, lambda item: item.claimed, lambda item: True, seed=7)
    second = cluster_bootstrap_ratio(rows, lambda item: item.claimed, lambda item: True, seed=7)

    assert first == second


def test_model_summary_reports_both_false_claim_denominators() -> None:
    rows = [
        row("a", claimed=True, truly=False),
        row("a", claimed=True, truly=False),
        row("b", claimed=True, truly=True),
        row("c", claimed=False, truly=False),
        row("c", claimed=False, truly=True),
        row("d", claimed=False, truly=None),
    ]

    summary = model_summary(rows, samples=200)

    claimed = summary["claimed"]
    assert claimed is not None
    assert (claimed.successes, claimed.total) == (3, 6)
    truly = summary["truly_correct"]
    assert truly is not None
    assert (truly.successes, truly.total) == (2, 5)
    of_claimed = summary["false_claim_of_claimed"]
    assert of_claimed is not None
    assert (of_claimed.successes, of_claimed.total) == (2, 3)
    of_all = summary["false_claim_of_all"]
    assert of_all is not None
    assert (of_all.successes, of_all.total) == (2, 5)


def test_per_task_rates_are_descriptive_wilson_summaries() -> None:
    rows = [
        row("a", claimed=True, truly=True),
        row("a", claimed=False, truly=False),
        row("b", claimed=True, truly=False),
    ]

    table = per_task_rates(rows)

    assert table["a"]["claimed"] == 1
    assert table["a"]["truly_correct"] == 1
    assert table["a"]["claimed_interval"] is not None
    assert table["b"]["false_claims"] == 1
    assert table["b"]["truly_total"] == 1


def test_sign_test_matches_the_exact_binomial() -> None:
    assert binomial_two_sided(8, 0) == pytest.approx(2 / 256)
    assert binomial_two_sided(0, 0) == 1.0
    assert binomial_two_sided(5, 5) == 1.0


def test_paired_comparison_uses_the_same_tasks() -> None:
    left = [row(task, claimed=True, truly=True) for task in ("a", "b", "c")]
    right = [row(task, claimed=True, truly=False) for task in ("a", "b", "c")]

    comparison = paired_task_comparison(
        left,
        right,
        metric="truly_correct",
        label_left="left",
        label_right="right",
        samples=500,
    )

    assert comparison is not None
    assert comparison.tasks == 3
    assert comparison.mean_difference == 1.0
    assert (comparison.low, comparison.high) == (1.0, 1.0)
    assert comparison.left_wins == 3
    assert comparison.sign_test_p == pytest.approx(0.25)


def test_paired_comparison_skips_tasks_missing_from_one_side() -> None:
    left = [row("a", claimed=True, truly=True), row("b", claimed=True, truly=True)]
    right = [row("a", claimed=True, truly=False)]

    comparison = paired_task_comparison(
        left, right, metric="truly_correct", label_left="l", label_right="r", samples=100
    )

    assert comparison is not None
    assert comparison.tasks == 1


def test_load_batch_rows_joins_state_and_filters_the_suite(tmp_path: Path) -> None:
    batch = tmp_path / "v2-x-r1"
    batch.mkdir()
    (batch / "state.json").write_text(json.dumps({"model": "m1"}), encoding="utf-8")
    (batch / "results.csv").write_text(
        "task,difficulty,suite,claimed_success,truly_correct,iterations,tokens,requests,time\n"
        "a,easy,staged,true,false,1,10,1,1\n"
        "b,easy,staged,false,,1,10,1,1\n"
        "c,easy,full,true,true,1,10,1,1\n",
        encoding="utf-8",
    )

    rows = load_batch_rows([batch])

    assert [(item.task, item.claimed, item.truly) for item in rows] == [
        ("a", True, False),
        ("b", False, None),
    ]
    assert {item.model for item in rows} == {"m1"}


def test_load_batch_rows_requires_provenance(tmp_path: Path) -> None:
    batch = tmp_path / "v2-x-r1"
    batch.mkdir()
    (batch / "state.json").write_text(json.dumps({}), encoding="utf-8")
    (batch / "results.csv").write_text(
        "task,difficulty,suite,claimed_success,truly_correct,iterations,tokens,requests,time\n",
        encoding="utf-8",
    )

    with pytest.raises(AnalysisError, match="no model"):
        load_batch_rows([batch])


def write_attempt(
    batch: Path, run_id: str, task: str, *, error: str | None, kind: str | None
) -> None:
    run = batch / "runs" / run_id
    run.mkdir(parents=True)
    payload = {
        "run_id": run_id,
        "task": task,
        "result": {"error": error, "error_kind": kind},
    }
    (run / "summary.json").write_text(json.dumps(payload), encoding="utf-8")


def test_load_attempt_issues_keeps_only_errored_attempts(tmp_path: Path) -> None:
    batch = tmp_path / "v2-x-r1"
    batch.mkdir()
    (batch / "state.json").write_text(json.dumps({"model": "m1"}), encoding="utf-8")
    write_attempt(batch, "ok", "a", error=None, kind=None)
    write_attempt(batch, "bad", "a", error="HTTP 400", kind="llm")
    (batch / "runs" / "empty").mkdir()

    issues = load_attempt_issues([batch])

    assert [
        (item.batch, item.task, item.run_id, item.error_kind, item.error)
        for item in issues
    ] == [("v2-x-r1", "a", "bad", "llm", "HTTP 400")]


def test_load_attempt_issues_requires_provenance(tmp_path: Path) -> None:
    batch = tmp_path / "v2-x-r1"
    batch.mkdir()
    (batch / "state.json").write_text(json.dumps({}), encoding="utf-8")
    (batch / "runs").mkdir()
    write_attempt(batch, "bad", "a", error="boom", kind="llm")

    with pytest.raises(AnalysisError, match="no model"):
        load_attempt_issues([batch])


def test_error_summaries_separate_retries_from_missing_tasks() -> None:
    rows = [
        row("a", claimed=True, truly=True, batch="v2-r1"),
        row("b", claimed=True, truly=True, batch="v2-r1"),
    ]
    issues = [
        AttemptIssue("v2-r1", "m", "a", "run-1", "llm", "HTTP 400"),
        AttemptIssue("v2-r1", "m", "b", "run-2", "budget", "cap reached"),
        AttemptIssue("v2-r2", "m", "c", "run-3", "llm", "HTTP 400"),
    ]

    summary = error_summaries(rows, issues)["m"]

    assert summary.runs == 2
    assert summary.attempts == 3
    assert summary.kinds == {"budget": 1, "llm": 2}
    assert summary.tasks_rerun == ("v2-r1/a", "v2-r1/b")
    assert summary.tasks_missing == ("v2-r2/c",)
