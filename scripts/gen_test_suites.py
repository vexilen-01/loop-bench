"""Render the weak/strong test suites and the naive variant for every task.

`tests/` becomes the visible (weak) suite, `strong_tests/` the held-out suite
(the full original suite plus adversarial checks) and `naive/` a plausible but
wrong fix that passes weak and fails strong.

The split is deterministic and idempotent: run it again after editing the task
table, and the full suite is recovered from `strong_tests/` before the weak file
is rewritten. Run from anywhere:

    python scripts/gen_test_suites.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from gen_staged_tasks import STAGED_SPECS
from task_suites import SUITE_SPECS, write_task_suites

REPO = Path(__file__).resolve().parents[1]


def main() -> int:
    tasks_dir = REPO / "tasks"
    # Staged tasks are written whole by `gen_staged_tasks.py`; their weak/strong
    # split lives in that table, so this script only owns the core set.
    task_dirs = sorted(
        path
        for path in tasks_dir.iterdir()
        if path.is_dir() and path.name not in STAGED_SPECS
    )
    names = {path.name for path in task_dirs}
    missing = sorted(names - set(SUITE_SPECS))
    unknown = sorted(set(SUITE_SPECS) - names)
    if missing:
        print(f"tasks without a suite spec: {', '.join(missing)}", file=sys.stderr)
    if unknown:
        print(f"suite specs without a task: {', '.join(unknown)}", file=sys.stderr)
    if missing or unknown:
        return 1

    for task_dir in task_dirs:
        write_task_suites(task_dir)
    print(f"wrote weak/strong suites and naive variants for {len(task_dirs)} task(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
