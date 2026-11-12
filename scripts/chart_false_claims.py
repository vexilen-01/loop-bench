"""Chart: false claims per task, by model.

A false claim is a run that reported success on the visible (weak) suite and
then failed the held-out (strong) suite. The chart counts those runs per task
for every model found under `results/batches/v2-*`.

Requires matplotlib (see `requirements-analysis.txt`); the loop, the batch
runner and the test suite do not need it.

    python scripts/chart_false_claims.py
    python scripts/chart_false_claims.py --out docs/false-claims-per-task.png
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Sequence

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.analyze_phase3 import discover_batches, group_by_model  # noqa: E402
from src.analysis import AnalysisError, load_batch_rows  # noqa: E402

DEFAULT_RESULTS = REPO / "results" / "batches"
DEFAULT_OUT = REPO / "docs" / "false-claims-per-task.png"
COLORS = ("#2f6db3", "#c46a1b")


def false_claims_by_task(
    rows: Sequence,
) -> tuple[list[str], dict[str, list[int]]]:
    """Return (sorted tasks, {model: counts aligned to tasks})."""
    tasks = sorted({row.task for row in rows})
    by_model = group_by_model(rows)
    counts = {
        model: [
            sum(
                1
                for row in model_rows
                if row.task == task and row.claimed and row.truly is False
            )
            for task in tasks
        ]
        for model, model_rows in by_model.items()
    }
    return tasks, counts


def render_chart(
    tasks: Sequence[str],
    counts: dict[str, list[int]],
    out: Path,
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MultipleLocator

    fig, ax = plt.subplots(figsize=(11, 4.8))
    width = 0.8 / max(1, len(counts))
    positions = range(len(tasks))

    for index, (model, values) in enumerate(counts.items()):
        offsets = [position - 0.4 + width * (index + 0.5) for position in positions]
        bars = ax.bar(
            offsets,
            values,
            width=width,
            label=model,
            color=COLORS[index % len(COLORS)],
        )
        ax.bar_label(bars, fmt="%d", padding=2, fontsize=8)

    ax.set_xticks(list(positions))
    ax.set_xticklabels(tasks, rotation=30, ha="right")
    ax.set_ylabel("false claims (of 10 runs)")
    ax.set_title("Claimed success, failed the held-out suite")
    ax.set_ylim(0, 10.5)
    ax.yaxis.set_major_locator(MultipleLocator(2))
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.legend(title="model", frameon=False)
    fig.tight_layout()

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--suite", default="staged")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    batches = discover_batches(args.results_dir)
    if not batches:
        print(f"no v2-* batches under {args.results_dir}", file=sys.stderr)
        return 1
    try:
        rows = load_batch_rows(batches, suite=args.suite)
    except AnalysisError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if not rows:
        print(f"no `{args.suite}` rows in {len(batches)} batch(es)", file=sys.stderr)
        return 1

    tasks, counts = false_claims_by_task(rows)
    render_chart(tasks, counts, args.out)
    total = sum(sum(values) for values in counts.values())
    print(f"wrote {args.out} ({total} false claim(s) across {len(tasks)} task(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
