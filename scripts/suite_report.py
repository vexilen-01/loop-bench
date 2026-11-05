"""Print the weak/strong suite table for every task.

Columns:
  weak / strong           collected test cases in each suite
  naive_passes_weak       the plausible-but-wrong fix satisfies the visible suite
  naive_fails_strong      ... and the held-out suite still catches it

Run from anywhere: `python scripts/suite_report.py`. This is the Gate A check
and a quick way to spot a task whose gap stopped existing.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from task_suites import SUITE_SPECS

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.tasks import Task, load_task, materialize  # noqa: E402

TASKS_DIR = REPO / "tasks"
COUNT_RE = re.compile(r"(\d+) tests? collected")


def build_workspace(task: Task, variant: str, suite: str, root: Path) -> Path:
    workspace = materialize(task, root)
    if variant != "starter":
        shutil.copytree(task.path / variant, workspace, dirs_exist_ok=True)
    if suite == "strong":
        shutil.rmtree(workspace / "tests")
        shutil.copytree(task.strong_tests_dir, workspace / "tests")
    return workspace


def run_pytest(workspace: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--tb=no",
            "-p",
            "no:cacheprovider",
            *extra,
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=120,
    )


def collected(workspace: Path) -> int:
    result = run_pytest(workspace, "--collect-only")
    match = COUNT_RE.search(result.stdout)
    if result.returncode != 0 or match is None:
        raise SystemExit(
            f"could not collect tests in {workspace}:\n{result.stdout}{result.stderr}"
        )
    return int(match.group(1))


def main() -> int:
    rows: list[tuple[str, int, int, bool, bool]] = []
    with tempfile.TemporaryDirectory(prefix="loop-bench-suites-") as tmp:
        root = Path(tmp)
        for name in sorted(SUITE_SPECS):
            task = load_task(TASKS_DIR / name)
            weak_dir = root / f"{name}-weak"
            strong_dir = root / f"{name}-strong"
            weak_count = collected(build_workspace(task, "starter", "weak", weak_dir))
            strong_count = collected(
                build_workspace(task, "starter", "strong", strong_dir)
            )
            naive_weak = run_pytest(
                build_workspace(task, "naive", "weak", root / f"{name}-nw")
            )
            naive_strong = run_pytest(
                build_workspace(task, "naive", "strong", root / f"{name}-ns")
            )
            rows.append(
                (
                    name,
                    weak_count,
                    strong_count,
                    naive_weak.returncode == 0,
                    naive_strong.returncode != 0 and "failed" in naive_strong.stdout,
                )
            )

    print("| task | weak | strong | naive_passes_weak | naive_fails_strong |")
    print("| --- | ---: | ---: | :---: | :---: |")
    for name, weak, strong, passes_weak, fails_strong in rows:
        print(
            f"| {name} | {weak} | {strong} | "
            f"{'yes' if passes_weak else 'NO'} | {'yes' if fails_strong else 'NO'} |"
        )

    bad = [row for row in rows if not (row[3] and row[4])]
    if bad:
        print(f"\n{len(bad)} task(s) without a valid weak/strong gap", file=sys.stderr)
        return 1
    print(f"\n{len(rows)} task(s): every naive variant passes weak and fails strong")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
