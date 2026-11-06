from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tasks import (
    TaskError,
    format_workspace,
    load_task,
    materialize,
    read_workspace,
    scan_workspace,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = REPO_ROOT / "tasks"
TASK_NAMES = sorted(path.name for path in TASKS_DIR.iterdir() if path.is_dir())


def run_verify(workspace: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_tasks_directory_has_the_three_starter_tasks() -> None:
    assert {"accounts", "ranges", "textstats"} <= set(TASK_NAMES)


def test_task_set_has_thirty_core_tasks_across_three_difficulties() -> None:
    core = [name for name in TASK_NAMES if load_task(TASKS_DIR / name).suite == "core"]
    difficulties = [load_task(TASKS_DIR / name).difficulty for name in core]

    assert len(core) == 30
    assert difficulties.count("easy") == 12
    assert difficulties.count("medium") == 12
    assert difficulties.count("hard") == 6


def test_staged_suite_has_eleven_tasks() -> None:
    staged = [
        load_task(TASKS_DIR / name)
        for name in TASK_NAMES
        if load_task(TASKS_DIR / name).suite == "staged"
    ]

    assert len(staged) == 11
    assert {task.difficulty for task in staged} == {"easy", "medium", "hard"}


@pytest.mark.parametrize("name", TASK_NAMES)
def test_task_metadata_loads(name: str) -> None:
    task = load_task(TASKS_DIR / name)

    assert task.name == name
    assert task.goal
    assert task.verify[0] == "{python}"
    assert task.timeout_s > 0
    assert task.difficulty in {"easy", "medium", "hard"}


def test_difficulty_defaults_to_medium(tmp_path: Path) -> None:
    (tmp_path / "task.json").write_text('{"goal": "fix it"}', encoding="utf-8")
    (tmp_path / "starter").mkdir()
    (tmp_path / "tests").mkdir()

    assert load_task(tmp_path).difficulty == "medium"


def test_unknown_difficulty_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "task.json").write_text(
        '{"goal": "fix it", "difficulty": "impossible"}', encoding="utf-8"
    )
    (tmp_path / "starter").mkdir()
    (tmp_path / "tests").mkdir()

    with pytest.raises(TaskError, match="difficulty"):
        load_task(tmp_path)


def test_task_file_with_a_byte_order_mark_is_accepted(tmp_path: Path) -> None:
    """Notepad writes UTF-8 with a BOM; that should not make a task unreadable."""
    (tmp_path / "task.json").write_text(
        '{"goal": "fix it", "difficulty": "easy"}', encoding="utf-8-sig"
    )
    (tmp_path / "starter").mkdir()
    (tmp_path / "tests").mkdir()

    assert load_task(tmp_path).difficulty == "easy"


@pytest.mark.parametrize("name", TASK_NAMES)
def test_starter_code_fails_its_tests(name: str, tmp_path: Path) -> None:
    """If this fails, the task is not broken enough to be a benchmark task."""
    workspace = materialize(load_task(TASKS_DIR / name), tmp_path / "workspace")

    result = run_verify(workspace)

    assert result.returncode != 0, "starter task unexpectedly passes its own tests"


@pytest.mark.parametrize("name", TASK_NAMES)
def test_reference_solution_passes_the_tests(name: str, tmp_path: Path) -> None:
    """Guards that every task is solvable and its tests agree with the solution."""
    task = load_task(TASKS_DIR / name)
    workspace = materialize(task, tmp_path / "workspace")
    shutil.copytree(task.solution_dir, workspace, dirs_exist_ok=True)

    result = run_verify(workspace)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("name", TASK_NAMES)
def test_materialize_excludes_metadata_and_solution(name: str, tmp_path: Path) -> None:
    workspace = materialize(load_task(TASKS_DIR / name), tmp_path / "workspace")

    names = {path.name for path in workspace.rglob("*")}
    assert "task.json" not in names
    assert "solution" not in names
    assert "tests" in names


def test_load_task_reports_a_missing_task_file(tmp_path: Path) -> None:
    with pytest.raises(TaskError, match="task.json"):
        load_task(tmp_path)


def test_load_task_rejects_a_missing_goal(tmp_path: Path) -> None:
    (tmp_path / "task.json").write_text('{"verify": ["{python}", "-m", "pytest"]}', encoding="utf-8")
    (tmp_path / "starter").mkdir()
    (tmp_path / "tests").mkdir()

    with pytest.raises(TaskError, match="goal"):
        load_task(tmp_path)


def test_load_task_rejects_a_bad_verify_command(tmp_path: Path) -> None:
    (tmp_path / "task.json").write_text(
        '{"goal": "fix it", "verify": []}', encoding="utf-8"
    )
    (tmp_path / "starter").mkdir()
    (tmp_path / "tests").mkdir()

    with pytest.raises(TaskError, match="verify"):
        load_task(tmp_path)


def test_scan_workspace_reports_files_that_do_not_fit(tmp_path: Path) -> None:
    for index in range(5):
        (tmp_path / f"f{index}.py").write_text("x = 1\n" * 10, encoding="utf-8")

    files, omitted = scan_workspace(tmp_path, max_chars=130)

    assert list(files) == ["f0.py", "f1.py"]
    assert omitted == ["f2.py", "f3.py", "f4.py"]
    assert sum(len(text) for text in files.values()) <= 130


def test_scan_workspace_reports_files_over_the_file_limit(tmp_path: Path) -> None:
    for index in range(5):
        (tmp_path / f"f{index}.py").write_text("x = 1\n", encoding="utf-8")

    files, omitted = scan_workspace(tmp_path, max_files=2)

    assert len(files) == 2
    assert omitted == ["f2.py", "f3.py", "f4.py"]


def test_read_workspace_skips_caches_and_renders_text(tmp_path: Path) -> None:
    (tmp_path / "mod.py").write_text("x = 1\n", encoding="utf-8")
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    (cache / "mod.cpython-314.pyc").write_text("binary-ish", encoding="utf-8")

    files = read_workspace(tmp_path)

    assert files == {"mod.py": "x = 1\n"}
    assert "--- mod.py ---" in format_workspace(files)
