"""Benchmark task loading and workspace materialisation.

A task folder looks like:

    tasks/<name>/
      task.json          goal text + verify command (never copied)
      starter/           the buggy code the agent may edit
      tests/             the verifier's tests (read-only for the agent)
      solution/          reference fix, used only by the test suite

Only `starter/` and `tests/` are copied into the temporary workspace, so the
reference solution can never leak into the model's prompt.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

TASK_FILE = "task.json"
STARTER_DIR = "starter"
TESTS_DIR = "tests"
SOLUTION_DIR = "solution"
PYTHON_PLACEHOLDER = "{python}"
DEFAULT_VERIFY: tuple[str, ...] = (PYTHON_PLACEHOLDER, "-m", "pytest", "-q")
DEFAULT_TIMEOUT_S = 120.0
DIFFICULTIES = ("easy", "medium", "hard")
DEFAULT_DIFFICULTY = "medium"
SKIP_DIR_NAMES = {"__pycache__", ".pytest_cache", ".git", ".venv"}
MAX_WORKSPACE_FILES = 30
MAX_WORKSPACE_CHARS = 60_000


class TaskError(RuntimeError):
    """Raised when a task folder is missing or malformed."""


@dataclass(frozen=True)
class Task:
    name: str
    path: Path
    goal: str
    verify: tuple[str, ...] = DEFAULT_VERIFY
    timeout_s: float = DEFAULT_TIMEOUT_S
    difficulty: str = DEFAULT_DIFFICULTY

    @property
    def starter_dir(self) -> Path:
        return self.path / STARTER_DIR

    @property
    def tests_dir(self) -> Path:
        return self.path / TESTS_DIR

    @property
    def solution_dir(self) -> Path:
        return self.path / SOLUTION_DIR


def load_task(task_dir: Path | str) -> Task:
    path = Path(task_dir)
    if not path.is_dir():
        raise TaskError(f"Task folder not found: {path}")

    task_file = path / TASK_FILE
    if not task_file.is_file():
        raise TaskError(f"Missing {TASK_FILE} in {path}")

    try:
        # `utf-8-sig` accepts a BOM, which Windows editors like Notepad add.
        data = json.loads(task_file.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise TaskError(f"{task_file} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise TaskError(f"{task_file} must contain a JSON object")

    goal = data.get("goal")
    if not isinstance(goal, str) or not goal.strip():
        raise TaskError(f"{task_file} needs a non-empty 'goal' string")

    verify = data.get("verify", list(DEFAULT_VERIFY))
    if (
        not isinstance(verify, list)
        or not verify
        or not all(isinstance(part, str) and part for part in verify)
    ):
        raise TaskError(f"{task_file} 'verify' must be a non-empty list of strings")

    timeout_raw = data.get("timeout_s", DEFAULT_TIMEOUT_S)
    try:
        timeout_s = float(timeout_raw)
    except (TypeError, ValueError) as exc:
        raise TaskError(f"{task_file} 'timeout_s' must be a number") from exc
    if timeout_s <= 0:
        raise TaskError(f"{task_file} 'timeout_s' must be positive")

    name = data.get("name") or path.name

    difficulty = str(data.get("difficulty") or DEFAULT_DIFFICULTY).strip().lower()
    if difficulty not in DIFFICULTIES:
        raise TaskError(
            f"{task_file} 'difficulty' must be one of {', '.join(DIFFICULTIES)}"
        )

    if not (path / STARTER_DIR).is_dir():
        raise TaskError(f"Missing {STARTER_DIR}/ in {path}")
    if not (path / TESTS_DIR).is_dir():
        raise TaskError(f"Missing {TESTS_DIR}/ in {path}")

    return Task(
        name=str(name),
        path=path,
        goal=goal.strip(),
        verify=tuple(verify),
        timeout_s=timeout_s,
        difficulty=difficulty,
    )


def materialize(task: Task, dest: Path | str) -> Path:
    """Copy starter + tests into `dest`, which becomes the only workspace."""
    target = Path(dest)
    target.mkdir(parents=True, exist_ok=True)
    shutil.copytree(task.starter_dir, target, dirs_exist_ok=True)
    shutil.copytree(task.tests_dir, target / TESTS_DIR, dirs_exist_ok=True)
    return target


def read_workspace(
    root: Path | str,
    *,
    max_files: int = MAX_WORKSPACE_FILES,
    max_chars: int = MAX_WORKSPACE_CHARS,
) -> dict[str, str]:
    """Return `{relative posix path: text}` for the prompt, with size guards."""
    files, _ = scan_workspace(root, max_files=max_files, max_chars=max_chars)
    return files


def scan_workspace(
    root: Path | str,
    *,
    max_files: int = MAX_WORKSPACE_FILES,
    max_chars: int = MAX_WORKSPACE_CHARS,
) -> tuple[dict[str, str], list[str]]:
    """Like `read_workspace`, but also report which files did not fit.

    Files are included whole or not at all: a half-copied file in the prompt would
    invite the model to write a broken file back. The omitted paths are returned
    so the prompt can name them explicitly instead of pretending they are absent.
    """
    base = Path(root)
    files: dict[str, str] = {}
    omitted: list[str] = []
    used = 0

    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(base)
        if any(part in SKIP_DIR_NAMES for part in relative.parts):
            continue
        name = relative.as_posix()
        if len(files) >= max_files:
            omitted.append(name)
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if used + len(text) > max_chars:
            omitted.append(name)
            continue
        files[name] = text
        used += len(text)

    return files, omitted


def format_workspace(files: Mapping[str, str]) -> str:
    """Render a workspace snapshot for a prompt."""
    if not files:
        return "(workspace is empty)"
    chunks = []
    for rel_path, content in files.items():
        chunks.append(f"--- {rel_path} ---\n{content.rstrip()}")
    return "\n\n".join(chunks)
