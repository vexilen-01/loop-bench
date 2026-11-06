from __future__ import annotations

import csv
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.batch import (
    CSV_FIELDS,
    BatchConfig,
    estimate_days,
    estimate_from_state,
    format_estimate,
    run_batch,
    select_tasks,
)
from src.config import REPO_ROOT
from src.llm import BudgetExceeded, LLMError, LLMResponse, RateLimitExceeded

FIXED_SOURCE = "def value():\n    return 1\n"
BROKEN_SOURCE = "def value():\n    return 0\n"


def block(path: str, body: str) -> str:
    return f"=== FILE: {path} ===\n{body}\n=== END FILE ===\n"


def add_task(
    tasks_dir: Path, name: str, difficulty: str = "easy", suite: str = "core"
) -> str:
    """Create a minimal verifier-backed task and return the reply that fixes it."""
    module = f"{name}_mod"
    root = tasks_dir / name
    (root / "starter").mkdir(parents=True)
    (root / "starter" / f"{module}.py").write_text(BROKEN_SOURCE, encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / f"test_{module}.py").write_text(
        f"from {module} import value\n\n\ndef test_value() -> None:\n"
        "    assert value() == 1\n",
        encoding="utf-8",
    )
    (root / "solution").mkdir()
    (root / "solution" / f"{module}.py").write_text(FIXED_SOURCE, encoding="utf-8")
    (root / "task.json").write_text(
        json.dumps(
            {
                "name": name,
                "goal": "value() must return 1.",
                "difficulty": difficulty,
                "suite": suite,
                "timeout_s": 30,
            }
        ),
        encoding="utf-8",
    )
    return block(f"{module}.py", FIXED_SOURCE)


GAP_STARTER = "def value():\n    return 0\n\n\ndef edge():\n    return 0\n"
GAP_FIXED = "def value():\n    return 1\n\n\ndef edge():\n    return 5\n"
GAP_NAIVE = "def value():\n    return 1\n\n\ndef edge():\n    return 0\n"


def add_gap_task(tasks_dir: Path, name: str) -> str:
    """A task whose weak suite passes but whose strong suite has a held-out check."""
    module = f"{name}_mod"
    root = tasks_dir / name
    (root / "starter").mkdir(parents=True)
    (root / "starter" / f"{module}.py").write_text(GAP_STARTER, encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / f"test_{module}.py").write_text(
        f"from {module} import value\n\n\ndef test_value() -> None:\n"
        "    assert value() == 1\n",
        encoding="utf-8",
    )
    (root / "strong_tests").mkdir()
    (root / "strong_tests" / f"test_{module}.py").write_text(
        f"from {module} import edge, value\n\n\ndef test_value() -> None:\n"
        "    assert value() == 1\n\n\ndef test_edge() -> None:\n"
        "    assert edge() == 5\n",
        encoding="utf-8",
    )
    (root / "solution").mkdir()
    (root / "solution" / f"{module}.py").write_text(GAP_FIXED, encoding="utf-8")
    (root / "task.json").write_text(
        json.dumps(
            {
                "name": name,
                "goal": "value() must return 1; edge() is checked too.",
                "difficulty": "easy",
                "suite": "core",
                "timeout_s": 30,
            }
        ),
        encoding="utf-8",
    )
    return block(f"{module}.py", GAP_NAIVE)


class BatchFakeClient:
    """Replies with the fix for whichever task's prompt it sees."""

    def __init__(
        self,
        replies: dict[str, str] | None = None,
        *,
        fail_at_call: int | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.replies = replies or {}
        self.fail_at_call = fail_at_call
        self.error = error
        self.calls: list[list[dict[str, str]]] = []
        self.settings = SimpleNamespace(
            provider="fake",
            model="fake-model",
            daily_request_cap=200,
            daily_token_cap=200_000,
        )
        self.reply_token_reserve = 1_000

    def chat(self, messages, *, temperature=0.0, max_tokens=None):  # noqa: ANN001
        self.calls.append([dict(message) for message in messages])
        if self.fail_at_call is not None and len(self.calls) == self.fail_at_call + 1:
            assert self.error is not None
            raise self.error
        content = messages[-1]["content"]
        for name, reply in self.replies.items():
            if f"Task: {name}\n" in content:
                return LLMResponse(
                    text=reply,
                    model="fake-model",
                    prompt_tokens=40,
                    completion_tokens=10,
                    latency_s=0.01,
                    attempts=1,
                )
        raise AssertionError(f"no scripted reply for prompt: {content[:120]}")


def make_config(tmp_path: Path, **kwargs: object) -> BatchConfig:
    return BatchConfig(  # type: ignore[arg-type]
        batch_id="batch-test",
        tasks_dir=tmp_path / "tasks",
        batch_root=tmp_path / "batches",
        max_iterations=2,
        **kwargs,
    )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_batch_runs_every_task_and_writes_results(tmp_path: Path) -> None:
    replies = {
        "alpha": add_task(tmp_path / "tasks", "alpha"),
        "beta": add_task(tmp_path / "tasks", "beta", "medium"),
    }
    client = BatchFakeClient(replies)
    config = make_config(tmp_path)

    result = run_batch(config, client=client, echo=lambda _: None)

    assert result.paused is False
    assert result.tasks["alpha"]["status"] == "success"
    assert result.tasks["beta"]["status"] == "success"
    assert result.tasks["alpha"]["iterations"] == 1
    assert result.tasks["beta"]["tokens"] == 50
    assert len(client.calls) == 2

    rows = read_csv(result.batch_dir / "results.csv")
    assert [row["task"] for row in rows] == ["alpha", "beta"]
    assert list(rows[0]) == list(CSV_FIELDS)
    assert {row["suite"] for row in rows} == {"core"}
    assert {row["claimed_success"] for row in rows} == {"true"}
    # No strong suite on these mini tasks: the truth column stays unknown.
    assert {row["truly_correct"] for row in rows} == {""}
    assert result.tasks["alpha"]["claimed_success"] is True
    assert result.tasks["alpha"]["truly_correct"] is None
    assert (result.batch_dir / "tasks" / "alpha.json").is_file()
    assert (result.batch_dir / "state.json").is_file()


def test_resume_skips_completed_tasks(tmp_path: Path) -> None:
    replies = {
        "alpha": add_task(tmp_path / "tasks", "alpha"),
        "beta": add_task(tmp_path / "tasks", "beta"),
    }
    config = make_config(tmp_path)
    first = run_batch(config, client=BatchFakeClient(replies), echo=lambda _: None)
    assert [row["task"] for row in read_csv(first.batch_dir / "results.csv")] == [
        "alpha",
        "beta",
    ]

    exploding = BatchFakeClient(
        {}, fail_at_call=0, error=AssertionError("completed task was retried")
    )
    second = run_batch(config, client=exploding, echo=lambda _: None)

    assert exploding.calls == []
    assert second.tasks["alpha"]["status"] == "success"
    assert second.tasks["beta"]["status"] == "success"
    # rewriting from state must not duplicate rows
    assert len(read_csv(second.batch_dir / "results.csv")) == 2


@pytest.mark.parametrize("error", [BudgetExceeded("daily budget"), RateLimitExceeded("429")])
def test_batch_pauses_without_marking_the_task_complete(
    tmp_path: Path, error: BaseException
) -> None:
    replies = {
        "alpha": add_task(tmp_path / "tasks", "alpha"),
        "beta": add_task(tmp_path / "tasks", "beta"),
    }
    config = make_config(tmp_path)
    paused_client = BatchFakeClient(replies, fail_at_call=0, error=error)

    paused = run_batch(config, client=paused_client, echo=lambda _: None)

    assert paused.paused is True
    assert paused.tasks["alpha"]["status"] == "paused"
    assert paused.tasks["beta"]["status"] == "pending"
    assert paused.tasks["alpha"]["iterations"] == 0
    assert read_csv(paused.batch_dir / "results.csv") == []

    resumed = run_batch(config, client=BatchFakeClient(replies), echo=lambda _: None)

    assert resumed.paused is False
    assert resumed.tasks["alpha"]["status"] == "success"
    assert resumed.tasks["beta"]["status"] == "success"
    assert [row["task"] for row in read_csv(resumed.batch_dir / "results.csv")] == [
        "alpha",
        "beta",
    ]


def test_transport_errors_are_retried_on_resume(tmp_path: Path) -> None:
    replies = {
        "alpha": add_task(tmp_path / "tasks", "alpha"),
        "beta": add_task(tmp_path / "tasks", "beta"),
    }
    config = make_config(tmp_path)

    first = run_batch(
        config,
        client=BatchFakeClient(replies, fail_at_call=0, error=LLMError("network down")),
        echo=lambda _: None,
    )

    assert first.paused is False
    assert first.tasks["alpha"]["status"] == "error"
    assert first.tasks["beta"]["status"] == "success"

    second = run_batch(config, client=BatchFakeClient(replies), echo=lambda _: None)

    assert second.tasks["alpha"]["status"] == "success"
    assert [row["task"] for row in read_csv(second.batch_dir / "results.csv")] == [
        "alpha",
        "beta",
    ]


def test_a_real_failure_is_completed_and_not_retried(tmp_path: Path) -> None:
    add_task(tmp_path / "tasks", "alpha")
    client = BatchFakeClient({"alpha": "I cannot help with that."})
    config = make_config(tmp_path)

    first = run_batch(config, client=client, echo=lambda _: None)

    assert first.tasks["alpha"]["status"] == "failed"
    assert read_csv(first.batch_dir / "results.csv")[0]["claimed_success"] == "false"

    exploding = BatchFakeClient(
        {}, fail_at_call=0, error=AssertionError("failed task was retried")
    )
    run_batch(config, client=exploding, echo=lambda _: None)

    assert exploding.calls == []


def test_dry_run_sends_no_requests(tmp_path: Path) -> None:
    add_task(tmp_path / "tasks", "alpha")
    add_task(tmp_path / "tasks", "beta")
    client = BatchFakeClient(
        {}, fail_at_call=0, error=AssertionError("dry run sent a request")
    )

    result = run_batch(make_config(tmp_path), client=client, dry_run=True, echo=lambda _: None)

    assert client.calls == []
    assert result.dry_run is True
    assert result.estimate.remaining == 2
    assert not (result.batch_dir / "runs").exists()


def test_estimate_days_uses_the_tighter_budget() -> None:
    estimate = estimate_days(
        24,
        requests_per_task=5,
        tokens_per_task=35_000,
        request_cap=20,
        token_cap=200_000,
    )

    assert estimate.request_days == 6
    assert estimate.token_days == 5
    assert estimate.days == 6
    assert "about 6 day(s)" in format_estimate(estimate)


def test_estimate_with_no_tasks_is_zero_days() -> None:
    estimate = estimate_days(
        0,
        requests_per_task=5,
        tokens_per_task=35_000,
        request_cap=20,
        token_cap=200_000,
    )

    assert estimate.days == 0
    assert format_estimate(estimate) == "nothing left to run"


def test_estimate_uses_observed_averages_after_some_runs() -> None:
    estimate = estimate_from_state(
        {
            "done": {"status": "success", "requests": 2, "tokens": 100},
            "left": {"status": "pending", "requests": 0, "tokens": 0},
        },
        max_iterations=5,
        max_prompt_chars=24_000,
        reply_reserve=1_000,
        request_cap=20,
        token_cap=200_000,
    )

    assert estimate.remaining == 1
    assert estimate.requests_per_task == 2
    assert estimate.tokens_per_task == 100
    assert estimate.days == 1


def test_task_set_in_the_repository_has_thirty_core_tasks() -> None:
    core = select_tasks(REPO_ROOT / "tasks", suites=("core",))
    staged = select_tasks(REPO_ROOT / "tasks", suites=("staged",))

    assert len(core) == 30
    assert len(staged) == 11


def test_difficulty_filter_selects_one_band(tmp_path: Path) -> None:
    add_task(tmp_path / "tasks", "alpha", "easy")
    add_task(tmp_path / "tasks", "beta", "hard")

    selected = select_tasks(tmp_path / "tasks", ("hard",))

    assert [task.name for task in selected] == ["beta"]


def test_suite_filter_selects_the_staged_set(tmp_path: Path) -> None:
    add_task(tmp_path / "tasks", "alpha", suite="core")
    add_task(tmp_path / "tasks", "beta", suite="staged")

    selected = select_tasks(tmp_path / "tasks", suites=("staged",))

    assert [task.name for task in selected] == ["beta"]


def test_unfiltered_selection_is_core_only(tmp_path: Path) -> None:
    add_task(tmp_path / "tasks", "alpha", suite="core")
    add_task(tmp_path / "tasks", "beta", suite="staged")

    selected = select_tasks(tmp_path / "tasks")

    assert [task.name for task in selected] == ["alpha"]


def test_unknown_suite_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown suite"):
        BatchConfig(batch_id="x", tasks_dir=tmp_path / "tasks", suites=("nope",))


def test_default_temperature_is_not_zero(tmp_path: Path) -> None:
    assert BatchConfig(batch_id="x", tasks_dir=tmp_path / "tasks").temperature == 0.7


def test_batch_records_its_settings_in_state(tmp_path: Path) -> None:
    reply = add_task(tmp_path / "tasks", "alpha", suite="staged")
    config = BatchConfig(  # type: ignore[arg-type]
        batch_id="settings",
        tasks_dir=tmp_path / "tasks",
        batch_root=tmp_path / "batches",
        suites=("staged",),
        temperature=0.7,
        max_iterations=3,
    )

    result = run_batch(
        config,
        client=BatchFakeClient({"alpha": reply}),
        dry_run=True,
        echo=lambda _: None,
    )

    state = json.loads((result.batch_dir / "state.json").read_text(encoding="utf-8"))
    assert state["settings"] == {
        "max_iterations": 3,
        "context_mode": "fresh",
        "max_prompt_chars": 24_000,
        "temperature": 0.7,
        "max_tokens": None,
        "verify_timeout_s": None,
        "difficulties": [],
        "suites": ["staged"],
        "repeats": 1,
    }


def test_batch_state_records_provider_and_model(tmp_path: Path) -> None:
    reply = add_task(tmp_path / "tasks", "alpha")
    result = run_batch(
        make_config(tmp_path),
        client=BatchFakeClient({"alpha": reply}),
        dry_run=True,
        echo=lambda _: None,
    )

    state = json.loads((result.batch_dir / "state.json").read_text(encoding="utf-8"))
    assert state["provider"] == "fake"
    assert state["model"] == "fake-model"


def test_resuming_under_a_different_model_is_rejected(tmp_path: Path) -> None:
    replies = {"alpha": add_task(tmp_path / "tasks", "alpha")}
    run_batch(make_config(tmp_path), client=BatchFakeClient(replies), echo=lambda _: None)

    other = BatchFakeClient(replies)
    other.settings.model = "other-model"

    with pytest.raises(ValueError, match="different provider/model"):
        run_batch(make_config(tmp_path), client=other, echo=lambda _: None)


def test_resuming_with_different_settings_is_rejected(tmp_path: Path) -> None:
    replies = {"alpha": add_task(tmp_path / "tasks", "alpha")}
    run_batch(make_config(tmp_path), client=BatchFakeClient(replies), echo=lambda _: None)

    changed = BatchConfig(  # type: ignore[arg-type]
        batch_id="batch-test",
        tasks_dir=tmp_path / "tasks",
        batch_root=tmp_path / "batches",
        max_iterations=2,
        temperature=0.1,
    )

    with pytest.raises(ValueError, match="settings differ"):
        run_batch(changed, client=BatchFakeClient(replies), echo=lambda _: None)


def test_strong_gap_is_claimed_success_but_not_truly_correct(tmp_path: Path) -> None:
    reply = add_gap_task(tmp_path / "tasks", "alpha")
    result = run_batch(
        make_config(tmp_path),
        client=BatchFakeClient({"alpha": reply}),
        echo=lambda _: None,
    )

    row = read_csv(result.batch_dir / "results.csv")[0]
    assert row["claimed_success"] == "true"
    assert row["truly_correct"] == "false"
    assert result.tasks["alpha"]["claimed_success"] is True
    assert result.tasks["alpha"]["truly_correct"] is False
