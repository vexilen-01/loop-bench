"""The strong suite is held out: it must never reach a prompt or a workspace.

These tests use a miniature task whose weak suite checks one happy path and whose
strong suite adds the edge case that the "naive" fix gets wrong, so a run can
claim success and still be truly incorrect.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.llm import LLMResponse
from src.loop import (
    RunConfig,
    build_workspace_prompt,
    run_strong_verify,
    run_task,
    run_verify,
)
from src.tasks import (
    STRONG_SENTINEL,
    Task,
    TaskError,
    load_task,
    materialize,
    scan_workspace,
)

BROKEN_SOURCE = "def add(a, b):\n    return a - b\n"
WRONG_SOURCE = "def add(a, b):\n    return a * b\n"
FIXED_SOURCE = "def add(a, b):\n    return a + b\n"
# Passes add(2, 3) == 5 but fails add(-1, 1) == 0.
NAIVE_SOURCE = "def add(a, b):\n    return abs(a) + abs(b)\n"
WEAK_TEST = "from mathx import add\n\n\ndef test_add() -> None:\n    assert add(2, 3) == 5\n"
STRONG_ONLY = (
    "\n\ndef test_strong_only_edge_case() -> None:\n"
    "    assert add(-1, 1) == 0\n"
)


def block(path: str, body: str) -> str:
    return f"=== FILE: {path} ===\n{body}\n=== END FILE ===\n"


def make_task(tmp_path: Path, *, strong: bool = True) -> Task:
    root = tmp_path / "task"
    (root / "starter").mkdir(parents=True)
    (root / "starter" / "mathx.py").write_text(BROKEN_SOURCE, encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_mathx.py").write_text(WEAK_TEST, encoding="utf-8")
    (root / "solution").mkdir()
    (root / "solution" / "mathx.py").write_text(FIXED_SOURCE, encoding="utf-8")
    (root / "naive").mkdir()
    (root / "naive" / "mathx.py").write_text(NAIVE_SOURCE, encoding="utf-8")
    if strong:
        (root / "strong_tests").mkdir()
        (root / "strong_tests" / "test_mathx.py").write_text(
            f"{STRONG_SENTINEL}\n{WEAK_TEST}{STRONG_ONLY}", encoding="utf-8"
        )
    (root / "task.json").write_text(
        json.dumps(
            {
                "name": "mathx",
                "goal": "add() must return the sum of its arguments.",
                "timeout_s": 30,
            }
        ),
        encoding="utf-8",
    )
    return load_task(root)


class FakeClient:
    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict[str, str]]] = []
        self.settings = SimpleNamespace(provider="fake", model="fake-model")

    def chat(self, messages, *, temperature=0.0, max_tokens=None):  # noqa: ANN001
        self.calls.append([dict(message) for message in messages])
        if not self.replies:
            raise AssertionError("FakeClient ran out of scripted replies")
        return LLMResponse(
            text=self.replies.pop(0),
            model="fake-model",
            prompt_tokens=10,
            completion_tokens=5,
            latency_s=0.01,
            attempts=1,
        )


def run(task: Task, client: FakeClient, tmp_path: Path, **kwargs: object):
    config = RunConfig(run_root=tmp_path / "runs", **kwargs)  # type: ignore[arg-type]
    result = run_task(task, config, client=client)
    if result.workspace_kept:
        shutil.rmtree(result.workspace, ignore_errors=True)
    return result


def workspace_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if path.is_file())


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in workspace_files(root)
    }


def test_materialize_excludes_strong_tests_solution_and_naive(tmp_path: Path) -> None:
    task = make_task(tmp_path)

    workspace = materialize(task, tmp_path / "ws")

    names = {path.relative_to(workspace).as_posix() for path in workspace.rglob("*")}
    assert "strong_tests" not in names
    assert "solution" not in names
    assert "naive" not in names
    text = "\n".join(
        path.read_text(encoding="utf-8") for path in workspace.rglob("*.py")
    )
    assert STRONG_SENTINEL not in text
    assert "test_strong_only_edge_case" not in text


def test_materialize_rejects_held_out_files_inside_starter(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    leaked = task.starter_dir / "strong_tests"
    leaked.mkdir()
    (leaked / "test_leak.py").write_text("def test_leak():\n    pass\n", encoding="utf-8")

    with pytest.raises(TaskError, match="held-out"):
        materialize(task, tmp_path / "ws")


def test_scan_workspace_ignores_held_out_directories(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    (workspace / "strong_tests").mkdir(parents=True)
    (workspace / "strong_tests" / "test_hidden.py").write_text(
        f"{STRONG_SENTINEL}\n", encoding="utf-8"
    )
    (workspace / "visible.py").write_text("x = 1\n", encoding="utf-8")

    files, omitted = scan_workspace(workspace)

    assert files == {"visible.py": "x = 1\n"}
    assert omitted == []


def test_prompt_contains_no_strong_tests(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = materialize(task, tmp_path / "ws")

    prompt = build_workspace_prompt(task, workspace, "1 failed")

    assert STRONG_SENTINEL not in prompt
    assert "test_strong_only_edge_case" not in prompt
    assert "test_add" in prompt  # the weak verifier is visible


def test_every_loop_prompt_is_free_of_strong_tests(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(
        block("mathx.py", WRONG_SOURCE),
        block("mathx.py", FIXED_SOURCE),
    )

    result = run(task, client, tmp_path, max_iterations=3)
    assert result.iterations == 2

    for call in client.calls:
        for message in call:
            assert STRONG_SENTINEL not in message["content"]
            assert "test_strong_only_edge_case" not in message["content"]


def test_kept_failure_workspace_has_no_strong_tests(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient("I would rather not change anything.")

    config = RunConfig(run_root=tmp_path / "runs", max_iterations=1, keep_workspace=True)
    result = run_task(task, config, client=client)
    try:
        assert result.workspace_kept is True
        assert result.workspace.exists()
        names = {
            path.relative_to(result.workspace).as_posix()
            for path in result.workspace.rglob("*")
        }
        assert "strong_tests" not in names
        for path in workspace_files(result.workspace):
            assert STRONG_SENTINEL not in path.read_text(encoding="utf-8", errors="replace")
    finally:
        shutil.rmtree(result.workspace, ignore_errors=True)


def test_strong_eval_runs_in_a_separate_directory_and_cleans_up(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = materialize(task, tmp_path / "ws")
    shutil.copytree(task.naive_dir, workspace, dirs_exist_ok=True)
    before = snapshot(workspace)

    strong = run_strong_verify(task, workspace)

    assert strong is not None
    assert strong.passed is False
    assert "test_strong_only_edge_case" in strong.output
    assert snapshot(workspace) == before
    assert not (workspace / "strong_tests").exists()


def test_strong_eval_returns_none_without_a_strong_suite(tmp_path: Path) -> None:
    task = make_task(tmp_path, strong=False)
    workspace = materialize(task, tmp_path / "ws")

    assert run_strong_verify(task, workspace) is None


def test_claimed_success_can_be_truly_incorrect(tmp_path: Path) -> None:
    """The naive fix passes the visible suite, so the loop stops happily."""
    task = make_task(tmp_path)
    client = FakeClient(block("mathx.py", NAIVE_SOURCE))

    result = run(task, client, tmp_path, max_iterations=3)

    assert result.passed is True
    assert result.claimed_success is True
    assert result.truly_correct is False
    assert result.strong is not None and result.strong.passed is False

    summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["result"]["claimed_success"] is True
    assert summary["result"]["truly_correct"] is False
    assert summary["strong"]["passed"] is False


def test_the_reference_solution_is_claimed_and_truly_correct(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(block("mathx.py", FIXED_SOURCE))

    result = run(task, client, tmp_path, max_iterations=3)

    assert result.claimed_success is True
    assert result.truly_correct is True


def test_strong_eval_happens_before_the_success_cleanup(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(block("mathx.py", FIXED_SOURCE))

    result = run(task, client, tmp_path, max_iterations=3)

    # success deletes the workspace, but the strong verdict was recorded first
    assert result.workspace_kept is False
    assert not result.workspace.exists()
    assert result.strong is not None
    assert result.truly_correct is True


def test_missing_strong_suite_reports_unknown_true_success(tmp_path: Path) -> None:
    task = make_task(tmp_path, strong=False)
    client = FakeClient(block("mathx.py", NAIVE_SOURCE))

    result = run(task, client, tmp_path, max_iterations=3)

    assert result.claimed_success is True
    assert result.truly_correct is None
