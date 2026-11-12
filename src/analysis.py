"""Stage C analysis: counts, cluster-bootstrap intervals and paired comparisons.

Why clusters, not runs
----------------------
The unit of replication is the **task**, not the run. Ten repeats of the same task
are repeated measurements of one task, not ten independent samples of task
difficulty; treating them as independent would make every interval too narrow and
every comparison look more certain than it is. The headline intervals therefore
come from a task-level cluster bootstrap: whole tasks are resampled with
replacement (fixed seed), and runs are pooled inside each sampled task. Wilson
intervals are still reported per task, but they are **descriptive** summaries of
that task's repeats, not the headline uncertainty.

The false-claim rate is reported two ways: over all completed runs, and over runs
that claimed success (a precision-style denominator). Both use the same cluster
bootstrap.

Everything here is stdlib-only so it can run on a bare checkout.
"""

from __future__ import annotations

import csv
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

DEFAULT_SEED = 20261106
DEFAULT_SAMPLES = 10_000
Z_95 = 1.959963984540054
STAGED_SUITE = "staged"


class AnalysisError(RuntimeError):
    """Raised when a batch cannot be read or lacks provenance."""


@dataclass(frozen=True)
class RunRow:
    batch: str
    model: str
    task: str
    suite: str
    claimed: bool
    truly: bool | None


@dataclass(frozen=True)
class RateSummary:
    successes: int
    total: int
    estimate: float
    low: float
    high: float
    samples: int


@dataclass(frozen=True)
class PairedComparison:
    label_left: str
    label_right: str
    metric: str
    tasks: int
    mean_difference: float
    low: float
    high: float
    left_wins: int
    right_wins: int
    ties: int
    sign_test_p: float


@dataclass(frozen=True)
class AttemptIssue:
    """An attempt that stopped on an error instead of a completed run.

    Errored attempts live in `runs/*/summary.json` with `result.stop_reason` set
    to `error`. They are deliberately kept out of the claimed/truly-correct
    rates: a run that never produced edits says nothing about the claim.
    """

    batch: str
    model: str
    task: str
    run_id: str
    error_kind: str
    error: str


@dataclass(frozen=True)
class ErrorSummary:
    """Per-model error counts, kept separate from the claim rates."""

    model: str
    runs: int
    attempts: int
    kinds: dict[str, int]
    tasks_rerun: tuple[str, ...]
    tasks_missing: tuple[str, ...]


def _parse_bool(text: str) -> bool | None:
    value = text.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    return None


def load_batch_rows(
    batch_dirs: Iterable[Path],
    *,
    suite: str | None = STAGED_SUITE,
) -> list[RunRow]:
    """Read `results.csv` plus the model recorded in each batch's `state.json`."""
    rows: list[RunRow] = []
    for directory in batch_dirs:
        state_path = Path(directory) / "state.json"
        csv_path = Path(directory) / "results.csv"
        if not csv_path.is_file():
            continue
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AnalysisError(f"{directory}: unreadable state.json") from exc
        model = str(state.get("model") or "")
        if not model:
            raise AnalysisError(f"{directory}: state.json has no model")
        with csv_path.open(encoding="utf-8", newline="") as handle:
            for record in csv.DictReader(handle):
                row_suite = record.get("suite", "")
                if suite is not None and row_suite != suite:
                    continue
                rows.append(
                    RunRow(
                        batch=Path(directory).name,
                        model=model,
                        task=record["task"],
                        suite=row_suite,
                        claimed=_parse_bool(record.get("claimed_success", "")) is True,
                        truly=_parse_bool(record.get("truly_correct", "")),
                    )
                )
    return rows


# ---------------------------------------------------------------------------
# Errored attempts
# ---------------------------------------------------------------------------


def load_attempt_issues(
    batch_dirs: Iterable[Path],
) -> list[AttemptIssue]:
    """Read every `runs/*/summary.json` and keep the attempts that errored.

    A batch is single-suite in practice, so issues are attributed to the batch's
    model without a suite filter. Successful attempts contribute nothing.
    """
    issues: list[AttemptIssue] = []
    for directory in batch_dirs:
        directory = Path(directory)
        runs_dir = directory / "runs"
        if not runs_dir.is_dir():
            continue
        state_path = directory / "state.json"
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AnalysisError(f"{directory}: unreadable state.json") from exc
        model = str(state.get("model") or "")
        if not model:
            raise AnalysisError(f"{directory}: state.json has no model")
        for run_dir in sorted(runs_dir.iterdir()):
            summary_path = run_dir / "summary.json"
            if not summary_path.is_file():
                continue
            try:
                data = json.loads(summary_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise AnalysisError(f"{summary_path}: unreadable summary.json") from exc
            result = data.get("result") or {}
            error = result.get("error")
            if not error:
                continue
            issues.append(
                AttemptIssue(
                    batch=directory.name,
                    model=model,
                    task=str(data.get("task") or run_dir.name),
                    run_id=str(data.get("run_id") or run_dir.name),
                    error_kind=str(result.get("error_kind") or "unknown"),
                    error=str(error),
                )
            )
    return issues


# ---------------------------------------------------------------------------
# Interval helpers
# ---------------------------------------------------------------------------


def wilson_interval(successes: int, total: int, z: float = Z_95) -> tuple[float, float] | None:
    """Wilson score interval for one task. Descriptive, not the headline CI."""
    if total <= 0:
        return None
    if successes < 0 or successes > total:
        raise ValueError("successes must be between 0 and total")
    p = successes / total
    z2 = z * z
    denominator = 1 + z2 / total
    centre = (p + z2 / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z2 / (4 * total * total)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _percentile(values: Sequence[float], fraction: float) -> float:
    """Nearest-rank percentile on a sorted copy."""
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(fraction * (len(ordered) - 1))))
    return ordered[index]


def cluster_bootstrap_ratio(
    rows: Sequence[RunRow],
    numerator: Callable[[RunRow], bool],
    denominator: Callable[[RunRow], bool],
    *,
    seed: int = DEFAULT_SEED,
    samples: int = DEFAULT_SAMPLES,
    confidence: float = 0.95,
) -> RateSummary | None:
    """Resample **tasks** with replacement and pool their numerator/denominator.

    Runs are not independent within a task, so the task is the resampling unit.
    Samples with an empty denominator (possible when a task contributes no
    eligible runs) are discarded.
    """
    if samples < 1:
        raise ValueError("samples must be >= 1")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")

    per_task: dict[str, list[int]] = {}
    for row in rows:
        stats = per_task.setdefault(row.task, [0, 0])
        if denominator(row):
            stats[1] += 1
            if numerator(row):
                stats[0] += 1
    if not per_task:
        return None

    total_num = sum(item[0] for item in per_task.values())
    total_den = sum(item[1] for item in per_task.values())
    if total_den == 0:
        return None

    tasks = sorted(per_task)
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(samples):
        num = den = 0
        for _ in range(len(tasks)):
            n, d = per_task[tasks[rng.randrange(len(tasks))]]
            num += n
            den += d
        if den:
            draws.append(num / den)
    if not draws:
        return None

    tail = (1 - confidence) / 2
    return RateSummary(
        successes=total_num,
        total=total_den,
        estimate=total_num / total_den,
        low=_percentile(draws, tail),
        high=_percentile(draws, 1 - tail),
        samples=len(draws),
    )


def model_summary(
    rows: Sequence[RunRow],
    *,
    samples: int = DEFAULT_SAMPLES,
    seed: int = DEFAULT_SEED,
) -> dict[str, RateSummary | None]:
    """Claimed/true rates and both false-claim denominators for one model's rows."""
    eligible_true = [row for row in rows if row.truly is not None]
    claimed = [row for row in rows if row.claimed and row.truly is not None]
    return {
        "claimed": cluster_bootstrap_ratio(
            rows, lambda row: row.claimed, lambda row: True, samples=samples, seed=seed
        ),
        "truly_correct": cluster_bootstrap_ratio(
            eligible_true, lambda row: bool(row.truly), lambda row: True,
            samples=samples, seed=seed,
        ),
        "false_claim_of_claimed": cluster_bootstrap_ratio(
            claimed, lambda row: row.truly is False, lambda row: True,
            samples=samples, seed=seed,
        ),
        "false_claim_of_all": cluster_bootstrap_ratio(
            eligible_true, lambda row: row.claimed and row.truly is False,
            lambda row: True, samples=samples, seed=seed,
        ),
    }


def per_task_rates(rows: Sequence[RunRow]) -> dict[str, dict[str, object]]:
    """Per-task counts and descriptive Wilson intervals."""
    grouped: dict[str, list[RunRow]] = {}
    for row in rows:
        grouped.setdefault(row.task, []).append(row)
    result: dict[str, dict[str, object]] = {}
    for task, task_rows in sorted(grouped.items()):
        claimed = sum(1 for row in task_rows if row.claimed)
        trues = [row for row in task_rows if row.truly is not None]
        true_count = sum(1 for row in trues if row.truly)
        result[task] = {
            "runs": len(task_rows),
            "claimed": claimed,
            "claimed_interval": wilson_interval(claimed, len(task_rows)),
            "truly_correct": true_count,
            "truly_total": len(trues),
            "truly_interval": wilson_interval(true_count, len(trues)),
            "false_claims": sum(
                1 for row in trues if row.claimed and row.truly is False
            ),
        }
    return result


def error_summaries(
    rows: Sequence[RunRow],
    issues: Sequence[AttemptIssue],
) -> dict[str, ErrorSummary]:
    """Per-model error counts, separate from the claimed/truly-correct rates.

    `tasks_rerun` lists the batch/task pairs that errored at least once and also
    have a completed run, i.e. the retry produced a usable measurement.
    `tasks_missing` lists errored pairs with no completed run at all.
    """
    completed: dict[str, set[tuple[str, str]]] = {}
    runs: dict[str, int] = {}
    for row in rows:
        completed.setdefault(row.model, set()).add((row.batch, row.task))
        runs[row.model] = runs.get(row.model, 0) + 1

    result: dict[str, ErrorSummary] = {}
    models = sorted(set(runs) | {issue.model for issue in issues})
    for model in models:
        model_issues = [issue for issue in issues if issue.model == model]
        present = completed.get(model, set())
        rerun = sorted(
            {f"{issue.batch}/{issue.task}" for issue in model_issues}
            & {f"{batch}/{task}" for batch, task in present}
        )
        everything = {f"{issue.batch}/{issue.task}" for issue in model_issues}
        kinds = Counter(issue.error_kind for issue in model_issues)
        result[model] = ErrorSummary(
            model=model,
            runs=runs.get(model, 0),
            attempts=len(model_issues),
            kinds=dict(sorted(kinds.items())),
            tasks_rerun=tuple(rerun),
            tasks_missing=tuple(sorted(everything - set(rerun))),
        )
    return result


# ---------------------------------------------------------------------------
# Paired comparisons
# ---------------------------------------------------------------------------


def _task_metric(rows: Sequence[RunRow], metric: str) -> dict[str, float]:
    grouped: dict[str, list[RunRow]] = {}
    for row in rows:
        grouped.setdefault(row.task, []).append(row)
    values: dict[str, float] = {}
    for task, task_rows in grouped.items():
        if metric == "claimed":
            values[task] = sum(1 for row in task_rows if row.claimed) / len(task_rows)
        elif metric == "truly_correct":
            eligible = [row for row in task_rows if row.truly is not None]
            if eligible:
                values[task] = sum(1 for row in eligible if row.truly) / len(eligible)
        elif metric == "false_claim":
            claimed = [row for row in task_rows if row.claimed and row.truly is not None]
            if claimed:
                values[task] = sum(1 for row in claimed if row.truly is False) / len(claimed)
        else:
            raise ValueError(f"unknown metric: {metric}")
    return values


def binomial_two_sided(wins: int, losses: int) -> float:
    """Exact two-sided sign test over non-tied pairs (ties are excluded)."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def paired_task_comparison(
    left: Sequence[RunRow],
    right: Sequence[RunRow],
    *,
    metric: str,
    label_left: str,
    label_right: str,
    samples: int = DEFAULT_SAMPLES,
    seed: int = DEFAULT_SEED,
    confidence: float = 0.95,
) -> PairedComparison | None:
    """Compare two conditions task-by-task (the same tasks are in both)."""
    left_values = _task_metric(left, metric)
    right_values = _task_metric(right, metric)
    shared = sorted(set(left_values) & set(right_values))
    if not shared:
        return None

    differences = [left_values[task] - right_values[task] for task in shared]
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(samples):
        total = 0.0
        for _ in range(len(shared)):
            total += differences[rng.randrange(len(shared))]
        draws.append(total / len(shared))
    tail = (1 - confidence) / 2

    left_wins = sum(1 for diff in differences if diff > 0)
    right_wins = sum(1 for diff in differences if diff < 0)
    return PairedComparison(
        label_left=label_left,
        label_right=label_right,
        metric=metric,
        tasks=len(shared),
        mean_difference=sum(differences) / len(differences),
        low=_percentile(draws, tail),
        high=_percentile(draws, 1 - tail),
        left_wins=left_wins,
        right_wins=right_wins,
        ties=len(differences) - left_wins - right_wins,
        sign_test_p=binomial_two_sided(left_wins, right_wins),
    )
