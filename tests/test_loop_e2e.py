from __future__ import annotations

import json
import shutil
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Iterator

import pytest

from src.llm import DailyCapExceeded, LLMResponse
from src.loop import (
    LoopConfigError,
    PROMPT_TRUNCATION_MARKER,
    PromptBudgetExceeded,
    RunConfig,
    StopReason,
    build_workspace_prompt,
    normalize_output,
    run_task,
    run_verify,
)
from src.tasks import Task, load_task, materialize

BROKEN_SOURCE = "def add(a, b):\n    return a - b\n"
FIXED_SOURCE = "def add(a, b):\n    return a + b\n"
WRONG_SOURCE = "def add(a, b):\n    return a * b\n"
TEST_SOURCE = "from mathx import add\n\n\ndef test_add() -> None:\n    assert add(2, 3) == 5\n"


def block(path: str, body: str) -> str:
    return f"=== FILE: {path} ===\n{body}\n=== END FILE ===\n"


def make_task(
    tmp_path: Path,
    *,
    broken: bool = True,
    verify: list[str] | None = None,
    timeout_s: float = 60,
) -> Task:
    root = tmp_path / "task"
    (root / "starter").mkdir(parents=True)
    (root / "starter" / "mathx.py").write_text(
        BROKEN_SOURCE if broken else FIXED_SOURCE, encoding="utf-8"
    )
    (root / "tests").mkdir()
    (root / "tests" / "test_mathx.py").write_text(TEST_SOURCE, encoding="utf-8")
    data: dict[str, object] = {
        "name": "mathx",
        "goal": "add() must return the sum of its arguments.",
        "timeout_s": timeout_s,
    }
    if verify is not None:
        data["verify"] = verify
    (root / "task.json").write_text(json.dumps(data), encoding="utf-8")
    return load_task(root)


class FakeClient:
    """Scripted stand-in for LLMClient: one reply per chat() call."""

    def __init__(
        self,
        *replies: str,
        prompt_tokens: int = 40,
        completion_tokens: int = 10,
        token_wait_s: float = 0.0,
        throttle_wait_s: float = 0.0,
    ) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict[str, str]]] = []
        self.settings = SimpleNamespace(provider="fake", model="fake-model", daily_request_cap=200)
        self.backend = SimpleNamespace(name="fake")
        self._prompt_tokens = prompt_tokens
        self._completion_tokens = completion_tokens
        self._token_wait_s = token_wait_s
        self._throttle_wait_s = throttle_wait_s

    def chat(self, messages, *, temperature=0.0, max_tokens=None):  # noqa: ANN001
        self.calls.append([dict(message) for message in messages])
        if not self.replies:
            raise AssertionError("FakeClient ran out of scripted replies")
        return LLMResponse(
            text=self.replies.pop(0),
            model="fake-model",
            prompt_tokens=self._prompt_tokens,
            completion_tokens=self._completion_tokens,
            latency_s=0.01 + self._token_wait_s + self._throttle_wait_s,
            attempts=1,
            token_wait_s=self._token_wait_s,
            throttle_wait_s=self._throttle_wait_s,
        )


@contextmanager
def run_loop(
    task: Task, client: FakeClient, tmp_path: Path, **config_kwargs: object
) -> Iterator[object]:
    config = RunConfig(run_root=tmp_path / "runs", **config_kwargs)  # type: ignore[arg-type]
    result = run_task(task, config, client=client)
    try:
        yield result
    finally:
        if result.workspace_kept:
            shutil.rmtree(result.workspace, ignore_errors=True)


def test_fixes_the_task_and_logs_the_iteration(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(block("mathx.py", FIXED_SOURCE))

    with run_loop(task, client, tmp_path, max_iterations=3) as result:
        assert result.passed is True
        assert result.stop_reason is StopReason.SUCCESS
        assert result.iterations == 1
        assert result.requests == 1
        assert result.baseline.passed is False

        summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
        assert summary["result"]["passed"] is True
        assert summary["result"]["stop_reason"] == "success"
        assert summary["task"] == "mathx"

        lines = (result.run_dir / "iterations.jsonl").read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1
        record = json.loads(lines[0])
        assert record["applied"] == ["mathx.py"]
        assert record["verify"]["passed"] is True
        assert record["stop_reason"] == "success"


def test_pacing_waits_are_logged_separately_from_model_latency(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(
        block("mathx.py", FIXED_SOURCE), token_wait_s=2.0, throttle_wait_s=0.5
    )

    with run_loop(task, client, tmp_path, max_iterations=1) as result:
        summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
        record = json.loads(
            (result.run_dir / "iterations.jsonl").read_text(encoding="utf-8").splitlines()[0]
        )

        assert result.token_wait_s == 2.0
        assert result.throttle_wait_s == 0.5
        assert result.llm_latency_s == pytest.approx(2.51)
        assert result.model_latency_s == pytest.approx(0.01)
        assert summary["result"]["token_wait_s"] == 2.0
        assert summary["result"]["throttle_wait_s"] == 0.5
        assert summary["result"]["model_latency_s"] == pytest.approx(0.01)
        assert record["token_wait_s"] == 2.0
        assert record["throttle_wait_s"] == 0.5
        assert record["model_latency_s"] == pytest.approx(0.01)


def test_takes_several_iterations_when_the_first_fix_is_wrong(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(
        block("mathx.py", WRONG_SOURCE),
        block("mathx.py", FIXED_SOURCE),
    )

    with run_loop(task, client, tmp_path, max_iterations=4) as result:
        assert result.passed is True
        assert result.iterations == 2
        assert result.requests == 2

        records = [
            json.loads(line)
            for line in (result.run_dir / "iterations.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        assert [record["verify"]["passed"] for record in records] == [False, True]
        assert records[1]["stop_reason"] == "success"


def test_stops_at_max_iterations(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient("Thinking.", "Still thinking.", "No changes.")

    with run_loop(task, client, tmp_path, max_iterations=3, no_progress_limit=10) as result:
        assert result.passed is False
        assert result.stop_reason is StopReason.MAX_ITERATIONS
        assert result.iterations == 3
        assert len(client.calls) == 3


def test_normalize_output_ignores_timing_and_colour() -> None:
    slow = "\x1b[31mFAILED tests/test_x.py::test_a\x1b[0m\n1 failed in 0.04s"
    fast = "FAILED tests/test_x.py::test_a\n1 failed in 12.90s"

    assert normalize_output(slow) == normalize_output(fast)

    different = normalize_output("FAILED tests/test_x.py::test_b\n1 failed in 0.04s")
    assert different != normalize_output(fast)


def test_stops_when_the_failure_output_repeats(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient("I would rather not.", "Still not changing anything.")

    with run_loop(task, client, tmp_path, max_iterations=5, no_progress_limit=2) as result:
        assert result.stop_reason is StopReason.NO_PROGRESS
        assert result.iterations == 2
        assert len(client.calls) == 2


def test_stops_on_the_token_cap(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(
        "Thinking.", "Thinking again.", "And again.",
        prompt_tokens=1000,
        completion_tokens=0,
    )

    with run_loop(
        task,
        client,
        tmp_path,
        max_iterations=5,
        no_progress_limit=10,
        token_cap=1500,
    ) as result:
        assert result.stop_reason is StopReason.TOKEN_CAP
        assert result.iterations == 2
        assert result.total_tokens == 2000


def test_stops_on_the_request_cap(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient("Thinking.", "Thinking again.")

    with run_loop(
        task,
        client,
        tmp_path,
        max_iterations=5,
        no_progress_limit=10,
        max_requests=1,
    ) as result:
        assert result.stop_reason is StopReason.REQUEST_CAP
        assert result.iterations == 1
        assert result.requests == 1


def test_rejects_edits_that_escape_the_workspace(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(block("../evil.py", "EVIL = 1"))

    with run_loop(task, client, tmp_path, max_iterations=1) as result:
        record = json.loads(
            (result.run_dir / "iterations.jsonl").read_text(encoding="utf-8").splitlines()[0]
        )
        assert record["applied"] == []
        assert len(record["rejected"]) == 1
        assert not (Path(result.workspace).parent / "evil.py").exists()


def test_already_passing_task_never_calls_the_model(tmp_path: Path) -> None:
    task = make_task(tmp_path, broken=False)
    client = FakeClient()

    with run_loop(task, client, tmp_path, max_iterations=3) as result:
        assert result.passed is True
        assert result.stop_reason is StopReason.SUCCESS
        assert result.iterations == 0
        assert client.calls == []
        assert result.baseline.passed is True


def test_persistent_context_keeps_one_conversation(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(
        block("mathx.py", WRONG_SOURCE),
        block("mathx.py", FIXED_SOURCE),
    )

    with run_loop(
        task, client, tmp_path, max_iterations=3, context_mode="persistent"
    ) as result:
        assert result.passed is True
        assert result.iterations == 2
        assert [message["role"] for message in client.calls[0]] == ["system", "user"]
        assert [message["role"] for message in client.calls[1]] == [
            "system",
            "user",
            "assistant",
            "user",
        ]
        assert "Files written: mathx.py" in client.calls[1][3]["content"]


def test_fresh_context_rebuilds_from_disk(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(
        block("mathx.py", WRONG_SOURCE),
        block("mathx.py", FIXED_SOURCE),
    )

    with run_loop(task, client, tmp_path, max_iterations=3, context_mode="fresh") as result:
        assert result.passed is True
        assert [message["role"] for message in client.calls[1]] == ["system", "user"]
        second_prompt = client.calls[1][1]["content"]
        assert "return a * b" in second_prompt  # the edited file is re-read from disk
        assert "Files written" not in second_prompt


def test_verify_does_not_run_stale_bytecode(tmp_path: Path) -> None:
    """A same-size edit in the same second must still be picked up by the verifier."""
    task = make_task(tmp_path)
    workspace = materialize(task, tmp_path / "ws")

    assert run_verify(task, workspace).passed is False

    # identical byte count to `a - b`, so a cached .pyc would look valid
    (workspace / "mathx.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    second = run_verify(task, workspace)

    assert second.passed is True, second.output
    assert not (workspace / "__pycache__").exists()


def test_budget_exhaustion_is_reported_as_a_budget_error(tmp_path: Path) -> None:
    """The batch runner keys its pause behaviour off error_kind, not the message."""
    task = make_task(tmp_path)
    client = FakeClient()

    def refuse(messages, *, temperature=0.0, max_tokens=None):  # noqa: ANN001
        raise DailyCapExceeded("Daily request cap reached for fake: 1/1 used today.")

    client.chat = refuse  # type: ignore[method-assign]

    with run_loop(task, client, tmp_path, max_iterations=2) as result:
        assert result.passed is False
        assert result.stop_reason is StopReason.ERROR
        assert result.error_kind == "budget"
        assert "DailyCapExceeded" in (result.error or "")


def test_workspace_prompt_refuses_when_the_files_do_not_fit(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = materialize(task, tmp_path / "ws")
    for index in range(6):
        (workspace / f"extra{index}.py").write_text("value = 1\n" * 40, encoding="utf-8")

    with pytest.raises(PromptBudgetExceeded, match="max_prompt_chars"):
        build_workspace_prompt(task, workspace, "FAILED tests/test_mathx.py", max_chars=900)


def test_workspace_prompt_clips_only_the_verifier_output(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = materialize(task, tmp_path / "ws")
    output = "FAILED tests/test_mathx.py::test_add\n" * 200

    prompt = build_workspace_prompt(task, workspace, output, max_chars=1_200)

    assert len(prompt) <= 1_200
    assert PROMPT_TRUNCATION_MARKER in prompt
    # the task file is included whole, never cut
    assert "def add(a, b):\n    return a - b\n" in prompt


def test_workspace_prompt_without_a_budget_includes_the_task(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    workspace = materialize(task, tmp_path / "ws")

    prompt = build_workspace_prompt(task, workspace, "boom")

    assert "mathx.py" in prompt
    assert "return a - b" in prompt


def test_persistent_context_is_trimmed_but_keeps_the_latest_verifier_output(
    tmp_path: Path,
) -> None:
    task = make_task(tmp_path)
    client = FakeClient(*(["Still thinking about it. " * 20] * 8))

    with run_loop(
        task,
        client,
        tmp_path,
        max_iterations=5,
        no_progress_limit=99,
        context_mode="persistent",
        max_prompt_chars=1600,
    ) as result:
        assert result.iterations == 5
        sizes = [sum(len(message["content"]) for message in call) for call in client.calls]
        assert max(sizes) <= 1600
        assert [message["role"] for message in client.calls[-1]][:2] == ["system", "user"]
        # growth is bounded, and the newest turn still carries the real failure
        assert len(client.calls[-1]) <= len(client.calls[0]) + 2
        assert "assert add(2, 3) == 5" in client.calls[-1][-1]["content"]


def test_refuses_a_task_that_cannot_fit_its_prompt(tmp_path: Path) -> None:
    task = make_task(tmp_path)
    client = FakeClient(block("mathx.py", FIXED_SOURCE))

    with run_loop(task, client, tmp_path, max_iterations=2, max_prompt_chars=800) as result:
        assert result.passed is False
        assert result.stop_reason is StopReason.ERROR
        assert result.error_kind == "prompt_budget"
        assert result.iterations == 0
        assert result.requests == 0
        assert client.calls == []
        summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
        assert summary["result"]["error_kind"] == "prompt_budget"


def test_verify_timeout_is_reported(tmp_path: Path) -> None:
    task = make_task(
        tmp_path,
        verify=["{python}", "-c", "import time; time.sleep(5)"],
        timeout_s=0.5,
    )
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    result = run_verify(task, workspace)

    assert result.passed is False
    assert result.timed_out is True
    assert "timed out" in result.output
    assert result.duration_s < 5


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_iterations": 0},
        {"token_cap": 0},
        {"max_requests": 0},
        {"context_mode": "hybrid"},
        {"no_progress_limit": 0},
        {"max_prompt_chars": 100},
    ],
)
def test_invalid_config_is_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(LoopConfigError):
        RunConfig(**kwargs)  # type: ignore[arg-type]
