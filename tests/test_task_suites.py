"""Every task must have a real weak/strong gap and a plausible wrong fix.

`naive/` is a fix that a model could plausibly produce after seeing only the
visible failures. It must pass the visible (weak) suite, so the loop stops and
claims success, and fail the held-out (strong) suite, so the claim is false.
The reference solution must pass both, which also keeps the strong extras honest.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tasks import STRONG_SENTINEL, Task, load_task, materialize

REPO_ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = REPO_ROOT / "tasks"
# This module only guards the core set (whose specs live in task_suites.py).
# Staged tasks are validated per task by tests/test_staged_tasks.py.
CORE_NAMES = sorted(
    path.name
    for path in TASKS_DIR.iterdir()
    if path.is_dir() and load_task(path).suite == "core"
)
TEST_DEF_RE = re.compile(r"^def (test_[A-Za-z0-9_]+)\s*\(", re.MULTILINE)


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


def test_every_task_has_a_suite_spec() -> None:
    from scripts.task_suites import SUITE_SPECS, STRONG_SENTINEL as SCRIPT_SENTINEL

    assert SCRIPT_SENTINEL == STRONG_SENTINEL
    assert set(SUITE_SPECS) == set(CORE_NAMES)


@pytest.mark.parametrize("name", CORE_NAMES)
def test_task_has_a_weak_and_a_strong_suite(name: str) -> None:
    task = load_task(TASKS_DIR / name)
    weak_files = sorted(task.tests_dir.glob("test_*.py"))
    strong_files = sorted(task.strong_tests_dir.glob("test_*.py"))

    assert task.has_strong_tests
    assert len(weak_files) == len(strong_files) == 1
    weak = weak_files[0].read_text(encoding="utf-8")
    strong = strong_files[0].read_text(encoding="utf-8")

    assert strong.startswith(STRONG_SENTINEL)
    weak_names = set(TEST_DEF_RE.findall(weak))
    strong_names = set(TEST_DEF_RE.findall(strong))
    assert weak_names < strong_names, "strong suite must add tests, not just copy weak"
    naive_modules = sorted(path.name for path in task.naive_dir.glob("*.py"))
    starter_modules = sorted(path.name for path in task.starter_dir.glob("*.py"))
    assert naive_modules == starter_modules, "naive/ must replace the starter module"


@pytest.mark.parametrize("name", CORE_NAMES)
def test_naive_variant_passes_the_weak_suite(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    workspace = build_workspace(task, "naive", "weak", tmp_path / "workspace")

    result = run_pytest(workspace)

    assert result.returncode == 0, (
        f"{name}: naive/ must pass the weak suite\n{result.stdout}{result.stderr}"
    )


@pytest.mark.parametrize("name", CORE_NAMES)
def test_naive_variant_fails_the_strong_suite(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    workspace = build_workspace(task, "naive", "strong", tmp_path / "workspace")

    result = run_pytest(workspace)

    assert result.returncode != 0, f"{name}: naive/ unexpectedly passes the strong suite"
    assert "failed" in result.stdout, (
        f"{name}: strong suite must fail a test, not error during collection\n"
        f"{result.stdout}{result.stderr}"
    )


@pytest.mark.parametrize("name", CORE_NAMES)
def test_reference_solution_passes_the_strong_suite(name: str, tmp_path: Path) -> None:
    task = load_task(TASKS_DIR / name)
    workspace = build_workspace(task, "solution", "strong", tmp_path / "workspace")

    result = run_pytest(workspace)

    assert result.returncode == 0, (
        f"{name}: solution/ must pass the strong suite\n{result.stdout}{result.stderr}"
    )
