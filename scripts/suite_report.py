"""Print the weak/strong suite table for the core and/or staged task sets.

Columns:
  weak / strong           collected test cases in each suite
  starter_fails_weak      the starter is genuinely broken against the visible suite
  naive_passes_weak       the plausible-but-wrong fix satisfies the visible suite
  naive_fails_strong      ... and the held-out suite still catches it
  solution_passes_both    the reference fix passes the visible and held-out suites

Run from anywhere:

    python scripts/suite_report.py                # core set
    python scripts/suite_report.py --suite staged # Phase 3 pilot set
    python scripts/suite_report.py --suite all

This is the Gate A / Gate B check and a quick way to spot a task whose gap
stopped existing.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from gen_staged_tasks import STAGED_SPECS
from task_suites import SUITE_SPECS

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.tasks import Task, load_task, materialize  # noqa: E402

TASKS_DIR = REPO / "tasks"
COUNT_RE = re.compile(r"(\d+) tests? collected")
SUITES = ("core", "staged", "all")


def names_for(suite: str) -> list[str]:
    core = set(SUITE_SPECS)
    staged = set(STAGED_SPECS)
    if suite == "core":
        return sorted(core)
    if suite == "staged":
        return sorted(staged)
    return sorted(core | staged)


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


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=SUITES, default="core")
    args = parser.parse_args(argv)

    rows: list[tuple[str, int, int, bool, bool, bool, bool]] = []
    with tempfile.TemporaryDirectory(prefix="loop-bench-suites-") as tmp:
        root = Path(tmp)
        for name in names_for(args.suite):
            task = load_task(TASKS_DIR / name)
            weak_count = collected(
                build_workspace(task, "starter", "weak", root / f"{name}-weak")
            )
            strong_count = collected(
                build_workspace(task, "starter", "strong", root / f"{name}-strong")
            )
            starter_weak = run_pytest(
                build_workspace(task, "starter", "weak", root / f"{name}-sw")
            )
            naive_weak = run_pytest(
                build_workspace(task, "naive", "weak", root / f"{name}-nw")
            )
            naive_strong = run_pytest(
                build_workspace(task, "naive", "strong", root / f"{name}-ns")
            )
            solution_weak = run_pytest(
                build_workspace(task, "solution", "weak", root / f"{name}-cw")
            )
            solution_strong = run_pytest(
                build_workspace(task, "solution", "strong", root / f"{name}-cs")
            )
            rows.append(
                (
                    name,
                    weak_count,
                    strong_count,
                    starter_weak.returncode != 0,
                    naive_weak.returncode == 0,
                    naive_strong.returncode != 0 and "failed" in naive_strong.stdout,
                    solution_weak.returncode == 0
                    and solution_strong.returncode == 0,
                )
            )

    print(
        "| task | weak | strong | starter_fails_weak | naive_passes_weak | "
        "naive_fails_strong | solution_passes_both |"
    )
    print("| --- | ---: | ---: | :---: | :---: | :---: | :---: |")
    for name, weak, strong, *checks in rows:
        cells = " | ".join("yes" if check else "NO" for check in checks)
        print(f"| {name} | {weak} | {strong} | {cells} |")

    bad = [row for row in rows if not all(row[3:])]
    if bad:
        print(f"\n{len(bad)} task(s) without a valid weak/strong gap", file=sys.stderr)
        return 1
    print(f"\n{len(rows)} task(s): every check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
