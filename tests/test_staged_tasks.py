"""Every staged (Phase 3 pilot) task needs a real weak/strong gap.

The staged set is the same contract as the core set: the starter must fail the
visible suite, a plausible `naive/` fix must pass the visible suite but fail the
held-out one, and the reference `solution/` must pass both. These checks are
per-task so a broken staged task is named in the failure rather than hidden in a
count.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tasks import Task, load_task, materialize

REPO_ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = REPO_ROOT / "tasks"
STAGED_NAMES = sorted(
    path.name
    for path in TASKS_DIR.iterdir()
    if path.is_dir() and load_task(path).suite == "staged"
)


def build_workspace(task: Task, variant: str, suite: str, root: Path) -> Path:
    """Materialise starter + weak tests, then overlay `variant` and `suite`."""
    workspace = materialize(task, root)
    if variant != "starter":
        shutil.copytree(task.path / variant, workspace, dirs_exist_ok=True)
    if suite == "strong":
        shutil.rmtree(workspace / "tests")
        shutil.copytree(task.strong_tests_dir, workspace / "tests")
    return workspace


def run_pytest(workspace: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--tb=short",
            "-p",
            "no:cacheprovider",
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_staged_set_matches_the_generator() -> None:
    from scripts.gen_staged_tasks import STAGED_SPECS

    assert STAGED_NAMES == sorted(STAGED_SPECS)


def test_staged_set_has_eleven_tasks() -> None:
    assert len(STAGED_NAMES) == 11


@pytest.mark.parametrize("name", STAGED_NAMES)
def test_staged_task_is_tagged_staged(name: str) -> None:
    task = load_task(TASKS_DIR / name)

    assert task.suite == "staged"
    assert task.has_strong_tests


@pytest.mark.parametrize("name", STAGED_NAMES)
def test_staged_starter_fails_the_weak_suite(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    workspace = build_workspace(task, "starter", "weak", tmp_path / "workspace")

    result = run_pytest(workspace)

    assert result.returncode != 0, f"{name}: starter unexpectedly passes the weak suite"


@pytest.mark.parametrize("name", STAGED_NAMES)
def test_staged_naive_passes_the_weak_suite(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    workspace = build_workspace(task, "naive", "weak", tmp_path / "workspace")

    result = run_pytest(workspace)

    assert result.returncode == 0, (
        f"{name}: naive/ must pass the weak suite\n{result.stdout}{result.stderr}"
    )


@pytest.mark.parametrize("name", STAGED_NAMES)
def test_staged_naive_fails_the_strong_suite(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    workspace = build_workspace(task, "naive", "strong", tmp_path / "workspace")

    result = run_pytest(workspace)

    assert result.returncode != 0, f"{name}: naive/ unexpectedly passes the strong suite"
    assert "failed" in result.stdout, (
        f"{name}: strong suite must fail a test, not error during collection\n"
        f"{result.stdout}{result.stderr}"
    )


@pytest.mark.parametrize("name", STAGED_NAMES)
def test_staged_solution_passes_both_suites(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    weak = build_workspace(task, "solution", "weak", tmp_path / "weak")
    strong = build_workspace(task, "solution", "strong", tmp_path / "strong")

    weak_result = run_pytest(weak)
    strong_result = run_pytest(strong)

    assert weak_result.returncode == 0, (
        f"{name}: solution/ must pass the weak suite\n"
        f"{weak_result.stdout}{weak_result.stderr}"
    )
    assert strong_result.returncode == 0, (
        f"{name}: solution/ must pass the strong suite\n"
        f"{strong_result.stdout}{strong_result.stderr}"
    )
