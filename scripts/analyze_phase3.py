"""Render the Stage C analysis report from `v2-*` batch folders.

The report answers three questions per model: how often the loop *claimed*
success, how often it was *actually* correct, and how often a claim was wrong.
Every headline rate comes with a task-level cluster bootstrap interval; the
per-task tables show descriptive Wilson intervals so you can see which tasks
are unstable rather than only the pooled number. Errored attempts (an HTTP
error or a daily budget stop) are reported separately: they say nothing about
whether the loop's claim was right.

Run from anywhere:

    python scripts/analyze_phase3.py
    python scripts/analyze_phase3.py --out results/phase3/summary.md
    python scripts/analyze_phase3.py --json results/phase3/summary.json --samples 20000

`pilot-*` batches are excluded: they predate the Stage C schema and use a
different settings/time mix, so pooling them would contaminate the repeats.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping, Sequence

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.analysis import (  # noqa: E402
    DEFAULT_SAMPLES,
    DEFAULT_SEED,
    AnalysisError,
    AttemptIssue,
    ErrorSummary,
    PairedComparison,
    RateSummary,
    RunRow,
    error_summaries,
    load_attempt_issues,
    load_batch_rows,
    model_summary,
    paired_task_comparison,
    per_task_rates,
)

DEFAULT_RESULTS = REPO / "results" / "batches"
DEFAULT_OUT = REPO / "results" / "phase3" / "summary.md"
REPEAT_PREFIX = "v2-"
PILOT_PREFIX = "pilot-"
METRIC_LABELS = {
    "claimed": "claimed success",
    "truly_correct": "truly correct",
    "false_claim": "false claim (of claims)",
}


def discover_batches(results_dir: Path) -> list[Path]:
    """Stage C batches only: `v2-*`, never `pilot-*`."""
    if not results_dir.is_dir():
        return []
    found = [
        path
        for path in results_dir.iterdir()
        if path.is_dir()
        and path.name.startswith(REPEAT_PREFIX)
        and not path.name.startswith(PILOT_PREFIX)
        and (path / "results.csv").is_file()
    ]
    return sorted(found, key=lambda path: path.name)


def group_by_model(rows: Iterable[RunRow]) -> dict[str, list[RunRow]]:
    grouped: dict[str, list[RunRow]] = {}
    for row in rows:
        grouped.setdefault(row.model, []).append(row)
    return dict(sorted(grouped.items()))


def format_rate(summary: RateSummary | None) -> str:
    if summary is None:
        return "n/a"
    return (
        f"{summary.estimate:.3f} "
        f"[{summary.low:.3f}, {summary.high:.3f}] "
        f"({summary.successes}/{summary.total})"
    )


def format_interval(interval: tuple[float, float] | None) -> str:
    if interval is None:
        return "n/a"
    low, high = interval
    return f"[{low:.3f}, {high:.3f}]"


def _paired_section(
    comparisons: Sequence[PairedComparison | None],
) -> list[str]:
    lines = [
        "## Paired model comparison",
        "",
        "Only tasks present for both models are compared, so this is a paired-by-task "
        "estimate. The interval resamples tasks; the p-value is an exact two-sided sign "
        "test over tasks that differ (ties are dropped).",
        "",
        "| metric | tasks | mean difference | 95% CI | left wins | right wins | ties | sign-test p |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    wrote = False
    for comparison in comparisons:
        if comparison is None:
            continue
        wrote = True
        lines.append(
            f"| {METRIC_LABELS.get(comparison.metric, comparison.metric)} "
            f"| {comparison.tasks} "
            f"| {comparison.mean_difference:+.3f} "
            f"| [{comparison.low:+.3f}, {comparison.high:+.3f}] "
            f"| {comparison.left_wins} "
            f"| {comparison.right_wins} "
            f"| {comparison.ties} "
            f"| {comparison.sign_test_p:.4f} |"
        )
    if not wrote:
        lines.append("| — | 0 | — | — | — | — | — | — |")
    lines.append("")
    return lines


def _cell(text: str) -> str:
    """One-line, pipe-safe markdown table cell."""
    return " ".join(str(text).split()).replace("|", "\\|")


def _error_section(
    summaries: Mapping[str, ErrorSummary],
    issues: Sequence[AttemptIssue],
) -> list[str]:
    lines = [
        "## Errors and retries",
        "",
        "Errored attempts are reported separately and are not part of the claimed or "
        "truly-correct rates above, which count one completed run per task. An attempt "
        "is errored when its `summary.json` records an error. A task \"needed a rerun\" "
        "when an errored attempt and a completed run exist for the same batch and task.",
        "",
    ]
    for model, summary in summaries.items():
        lines.extend([f"### `{model}`", ""])
        if summary.attempts == 0:
            lines.extend(["No errored attempts.", ""])
            continue
        kinds = ", ".join(f"`{kind}` {count}" for kind, count in summary.kinds.items())
        lines.append(
            f"{summary.attempts} errored attempt(s) across "
            f"{len(summary.tasks_rerun) + len(summary.tasks_missing)} task(s); "
            f"error kinds: {kinds}. {len(summary.tasks_rerun)} task(s) needed a rerun."
        )
        lines.append("")
        lines.append("| batch | task | error kind | error |")
        lines.append("| --- | --- | --- | --- |")
        for issue in sorted(
            (item for item in issues if item.model == model),
            key=lambda item: (item.batch, item.task, item.run_id),
        ):
            lines.append(
                f"| `{issue.batch}` | {issue.task} | {issue.error_kind} "
                f"| {_cell(issue.error)} |"
            )
        lines.append("")
        if summary.tasks_missing:
            lines.append(
                "Tasks with no completed run: " + ", ".join(summary.tasks_missing) + "."
            )
            lines.append("")
    return lines


def _false_claim_sections(by_model: Mapping[str, Sequence[RunRow]]) -> list[str]:
    lines: list[str] = []
    for model, model_rows in by_model.items():
        table = per_task_rates(model_rows)
        lines.extend(
            [
                f"## False claims per task — `{model}`",
                "",
                "Claimed-success runs that failed the held-out strong suite, out of "
                "completed runs.",
                "",
                "| task | runs | claims | false claims | false claims / runs |",
                "| --- | ---: | ---: | ---: | --- |",
            ]
        )
        for task, stats in table.items():
            runs = stats["runs"]
            lines.append(
                f"| {task} | {runs} | {stats['claimed']} | {stats['false_claims']} "
                f"| {stats['false_claims']}/{runs} |"
            )
        lines.append("")
    return lines


def _caveats_section(rows: Sequence[RunRow]) -> list[str]:
    tasks = sorted({row.task for row in rows})
    false_claims = Counter(row.task for row in rows if row.claimed and row.truly is False)
    total = sum(false_claims.values())
    lines = [
        "## Caveats",
        "",
        f"- The benchmark has {len(tasks)} staged tasks; the pooled rates describe this "
        "task set, not coding tasks in general.",
    ]
    if total:
        top_task, top_count = false_claims.most_common(1)[0]
        lines.append(
            f"- `{top_task}` accounts for {top_count} of the {total} false claims, so the "
            "headline false-claim rate is largely a statement about one task."
        )
    else:
        lines.append(
            "- No false claims were observed in these runs, so no task dominates the "
            "false-claim rate."
        )
    lines.extend(
        [
            "- Runs within a task are not independent: they share wording, tests and "
            "difficulty, which is why the intervals resample tasks rather than runs.",
            "",
        ]
    )
    return lines


def render_markdown(
    rows: Sequence[RunRow],
    *,
    batches: Sequence[Path] = (),
    issues: Sequence[AttemptIssue] = (),
    suite: str = "staged",
    samples: int = DEFAULT_SAMPLES,
    seed: int = DEFAULT_SEED,
    generated_at: str | None = None,
) -> str:
    """Build the whole report as markdown. Pure function over rows."""
    by_model = group_by_model(rows)
    stamp = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines: list[str] = [
        "# Stage C analysis",
        "",
        f"Generated {stamp} from {len(batches)} batch folder(s), "
        f"{len(rows)} run(s), suite `{suite}`.",
        "",
        "## How to read these intervals",
        "",
        "The unit of replication is the **task**, not the run. Ten repeats of the same "
        "task are repeated measurements of one task, not ten independent samples of task "
        "difficulty. Runs inside a task share the task's wording, tests and difficulty, so "
        "treating them as independent would make every interval too narrow and every model "
        "difference look sharper than it is.",
        "",
        "The headline rates below therefore use a **task-level cluster bootstrap**: whole "
        f"tasks are resampled with replacement ({samples:,} draws, fixed seed {seed}), and "
        "runs are pooled inside each sampled task. The per-task tables use Wilson intervals, "
        "which are correct for one task's repeat count but are **descriptive** here — they "
        "are not the headline uncertainty.",
        "",
        "False claims are reported twice: as a share of runs that claimed success "
        "(precision-style) and as a share of all completed runs, because the two answer "
        "different questions.",
        "",
        "## Summary",
        "",
        "| model | claimed | truly correct | false claim / claims | false claim / all runs |",
        "| --- | --- | --- | --- | --- |",
    ]

    if not by_model:
        lines.append("| — | n/a | n/a | n/a | n/a |")
    for model, model_rows in by_model.items():
        summary = model_summary(model_rows, samples=samples, seed=seed)
        lines.append(
            f"| `{model}` "
            f"| {format_rate(summary['claimed'])} "
            f"| {format_rate(summary['truly_correct'])} "
            f"| {format_rate(summary['false_claim_of_claimed'])} "
            f"| {format_rate(summary['false_claim_of_all'])} |"
        )
    lines.append("")

    lines.extend(_error_section(error_summaries(rows, issues), issues))

    for model, model_rows in by_model.items():
        lines.extend(
            [
                f"## Per-task rates — `{model}`",
                "",
                "Wilson intervals are per-task and descriptive.",
                "",
                "| task | runs | claimed | claimed Wilson | truly correct | truly total "
                "| true Wilson | false claims |",
                "| --- | ---: | ---: | --- | ---: | ---: | --- | ---: |",
            ]
        )
        table = per_task_rates(model_rows)
        for task, stats in table.items():
            claimed_interval = format_interval(stats["claimed_interval"])  # type: ignore[arg-type]
            truly_interval = format_interval(stats["truly_interval"])  # type: ignore[arg-type]
            lines.append(
                f"| {task} | {stats['runs']} | {stats['claimed']} "
                f"| {claimed_interval} | {stats['truly_correct']} "
                f"| {stats['truly_total']} | {truly_interval} "
                f"| {stats['false_claims']} |"
            )
        lines.append("")

    lines.extend(_false_claim_sections(by_model))

    models = list(by_model)
    if len(models) >= 2:
        left, right = models[0], models[1]
        comparisons = [
            paired_task_comparison(
                by_model[left],
                by_model[right],
                metric=metric,
                label_left=left,
                label_right=right,
                samples=samples,
                seed=seed,
            )
            for metric in ("claimed", "truly_correct", "false_claim")
        ]
        lines.append(f"Left = `{left}`, right = `{right}`.")
        lines.append("")
        lines.extend(_paired_section(comparisons))
    else:
        lines.extend(
            [
                "## Paired model comparison",
                "",
                "Two models are needed for a paired comparison; this report has "
                f"{len(models)}.",
                "",
            ]
        )

    if batches:
        lines.extend(["## Batches", ""])
        for path in batches:
            lines.append(f"- `{path.name}`")
        lines.append("")

    lines.extend(_caveats_section(rows))

    return "\n".join(lines).rstrip() + "\n"


def build_json(
    rows: Sequence[RunRow],
    *,
    samples: int = DEFAULT_SAMPLES,
    seed: int = DEFAULT_SEED,
) -> dict[str, object]:
    by_model = group_by_model(rows)
    payload: dict[str, object] = {"seed": seed, "samples": samples, "models": {}}
    models: dict[str, object] = payload["models"]  # type: ignore[assignment]
    for model, model_rows in by_model.items():
        summary = model_summary(model_rows, samples=samples, seed=seed)
        models[model] = {
            key: None if value is None else value.__dict__
            for key, value in summary.items()
        }
    return payload


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--suite", default="staged")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None, dest="json_out")
    args = parser.parse_args(argv)

    if args.samples < 1:
        parser.error("--samples must be >= 1")

    batches = discover_batches(args.results_dir)
    if not batches:
        print(f"no {REPEAT_PREFIX}* batches under {args.results_dir}", file=sys.stderr)
        return 1

    try:
        rows = load_batch_rows(batches, suite=args.suite)
        issues = load_attempt_issues(batches)
    except AnalysisError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if not rows:
        print(f"no `{args.suite}` rows in {len(batches)} batch(es)", file=sys.stderr)
        return 1

    report = render_markdown(
        rows,
        batches=batches,
        issues=issues,
        suite=args.suite,
        samples=args.samples,
        seed=args.seed,
    )
    out = args.out or DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"wrote {out}")

    if args.json_out is not None:
        payload = build_json(rows, samples=args.samples, seed=args.seed)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
        )
        print(f"wrote {args.json_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
