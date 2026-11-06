"""Resumable batch runner for the benchmark task set.

A batch directory holds everything a run needs to be inspected and resumed:

    results/batches/<batch-id>/
      state.json          one entry per task (status, tokens, requests, time)
      results.csv         one row per completed task
      tasks/<name>.json   compact result for one task
      runs/<run-id>/      the normal loop artifacts (iterations.jsonl + summary.json)

Resume with the same `--batch-id`; tasks whose verifier already passed (or that
exhausted their iterations) are skipped, while a budget or rate-limit pause leaves
the task pending so the next day can pick it up. Model edits still run in a
temporary copy, never in this repository.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Sequence

from src.config import REPO_ROOT, ConfigError
from src.llm import LLMClient
from src.loop import (
    DEFAULT_MAX_ITERATIONS,
    DEFAULT_MAX_PROMPT_CHARS,
    DEFAULT_TEMPERATURE,
    RunConfig,
    RunResult,
    run_task,
)
from src.tasks import (
    DEFAULT_SUITE,
    DIFFICULTIES,
    SUITES,
    Task,
    TaskError,
    load_task,
)

DEFAULT_TASKS_DIR = REPO_ROOT / "tasks"
DEFAULT_BATCH_ROOT = REPO_ROOT / "results" / "batches"
STATE_FILE = "state.json"
RESULTS_FILE = "results.csv"
CSV_FIELDS = (
    "task",
    "difficulty",
    "suite",
    "claimed_success",
    "truly_correct",
    "iterations",
    "tokens",
    "requests",
    "time",
)

# A task that reached one of these states is a result: success or a real failure to
# fix it. Budget/rate-limit pauses and transport errors are retried on resume.
COMPLETED_STATUSES = frozenset({"success", "failed"})
PAUSE_STATUS = "paused"
ERROR_STATUS = "error"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class BatchConfig:
    batch_id: str
    tasks_dir: Path = DEFAULT_TASKS_DIR
    batch_root: Path = DEFAULT_BATCH_ROOT
    difficulties: tuple[str, ...] = ()
    suites: tuple[str, ...] = ()
    max_iterations: int = DEFAULT_MAX_ITERATIONS
    context_mode: str = "fresh"
    max_prompt_chars: int = DEFAULT_MAX_PROMPT_CHARS
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int | None = None
    verify_timeout_s: float | None = None

    def __post_init__(self) -> None:
        if not self.batch_id.strip():
            raise ValueError("batch_id must not be empty")
        unknown = set(self.difficulties) - set(DIFFICULTIES)
        if unknown:
            raise ValueError(f"unknown difficulty: {', '.join(sorted(unknown))}")
        unknown = set(self.suites) - set(SUITES)
        if unknown:
            raise ValueError(f"unknown suite: {', '.join(sorted(unknown))}")
        # Reuse RunConfig's validation for the loop settings.
        RunConfig(
            max_iterations=self.max_iterations,
            context_mode=self.context_mode,
            max_prompt_chars=self.max_prompt_chars,
            verify_timeout_s=self.verify_timeout_s,
        )


@dataclass(frozen=True)
class BatchEstimate:
    remaining: int
    requests_per_task: float
    tokens_per_task: float
    request_cap: int | None
    token_cap: int | None
    request_days: int
    token_days: int
    days: int


@dataclass
class BatchRunResult:
    batch_dir: Path
    estimate: BatchEstimate
    tasks: dict[str, dict[str, object]]
    selected: tuple[str, ...] = ()
    paused: bool = False
    pause_reason: str | None = None
    dry_run: bool = False

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for entry in self.tasks.values():
            status = str(entry.get("status", "pending"))
            counts[status] = counts.get(status, 0) + 1
        return counts


def select_tasks(
    tasks_dir: Path | str = DEFAULT_TASKS_DIR,
    difficulties: Sequence[str] = (),
    suites: Sequence[str] = (),
) -> list[Task]:
    """Load every task folder, optionally filtered by difficulty and suite.

    No suite filter means the core set only: staged tasks are a pilot set and
    must be requested explicitly with `suites=("staged",)` / `--suite staged`.
    """
    root = Path(tasks_dir)
    wanted_difficulties = set(difficulties)
    wanted_suites = set(suites) or {DEFAULT_SUITE}
    selected: list[Task] = []
    for path in sorted(root.iterdir()):
        if not path.is_dir() or not (path / "task.json").is_file():
            continue
        task = load_task(path)
        if wanted_difficulties and task.difficulty not in wanted_difficulties:
            continue
        if wanted_suites and task.suite not in wanted_suites:
            continue
        selected.append(task)
    return selected


def estimate_days(
    remaining: int,
    *,
    requests_per_task: float,
    tokens_per_task: float,
    request_cap: int | None,
    token_cap: int | None,
) -> BatchEstimate:
    """Conservative number of provider days needed for the remaining tasks.

    Both caps are per day; the answer is the worse of the request and token
    estimates, because a task needs both to finish. A disabled cap contributes no
    constraint, and any work at all takes at least one day.
    """
    if remaining <= 0:
        return BatchEstimate(
            0, requests_per_task, tokens_per_task, request_cap, token_cap, 0, 0, 0
        )

    def days_for(total: float, cap: int | None) -> int:
        if not cap or total <= 0:
            return 0
        return max(1, math.ceil(total / cap))

    request_days = days_for(remaining * requests_per_task, request_cap)
    token_days = days_for(remaining * tokens_per_task, token_cap)
    return BatchEstimate(
        remaining=remaining,
        requests_per_task=requests_per_task,
        tokens_per_task=tokens_per_task,
        request_cap=request_cap,
        token_cap=token_cap,
        request_days=request_days,
        token_days=token_days,
        days=max(1, request_days, token_days),
    )


def estimate_from_state(
    tasks: Mapping[str, Mapping[str, object]],
    *,
    max_iterations: int,
    max_prompt_chars: int,
    reply_reserve: int,
    request_cap: int | None,
    token_cap: int | None,
) -> BatchEstimate:
    """Use observed per-task averages when available, otherwise worst-case defaults."""
    remaining = sum(
        1
        for entry in tasks.values()
        if str(entry.get("status", "pending")) not in COMPLETED_STATUSES
    )
    completed = [
        entry
        for entry in tasks.values()
        if str(entry.get("status")) in COMPLETED_STATUSES
    ]
    finished = [entry for entry in completed if int(entry.get("requests", 0) or 0) > 0]

    if finished:
        requests_per_task = sum(int(e["requests"]) for e in finished) / len(finished)
        tokens_per_task = sum(int(e.get("tokens", 0) or 0) for e in finished) / len(finished)
    else:
        requests_per_task = float(max_iterations)
        tokens_per_task = float(
            max_iterations * (max_prompt_chars // 4 + reply_reserve)
        )

    return estimate_days(
        remaining,
        requests_per_task=requests_per_task,
        tokens_per_task=tokens_per_task,
        request_cap=request_cap,
        token_cap=token_cap,
    )


def format_estimate(estimate: BatchEstimate) -> str:
    if estimate.remaining == 0:
        return "nothing left to run"
    return (
        f"remaining={estimate.remaining} tasks | "
        f"~{estimate.requests_per_task:.1f} requests and "
        f"~{estimate.tokens_per_task:.0f} tokens per task | caps "
        f"{estimate.request_cap or 'off'} req/day, "
        f"{estimate.token_cap or 'off'} tokens/day | "
        f"about {estimate.days} day(s) of provider quota"
    )


def load_state(path: Path) -> dict[str, object]:
    if not path.exists():
        return {"tasks": {}}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"tasks": {}}
    if not isinstance(raw, dict):
        return {"tasks": {}}
    tasks = raw.get("tasks")
    raw["tasks"] = tasks if isinstance(tasks, dict) else {}
    return raw


def save_state(path: Path, state: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def write_results_csv(path: Path, tasks: Mapping[str, Mapping[str, object]]) -> None:
    """Rewrite the table from state so a resume never duplicates rows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for name, entry in tasks.items():
            if str(entry.get("status")) not in COMPLETED_STATUSES:
                continue
            claimed = entry.get("claimed_success")
            if claimed is None:
                claimed = entry.get("status") == "success"
            truly = entry.get("truly_correct")
            writer.writerow(
                {
                    "task": name,
                    "difficulty": entry.get("difficulty", ""),
                    "suite": entry.get("suite", ""),
                    "claimed_success": "true" if claimed else "false",
                    "truly_correct": "" if truly is None else ("true" if truly else "false"),
                    "iterations": entry.get("iterations", 0),
                    "tokens": entry.get("tokens", 0),
                    "requests": entry.get("requests", 0),
                    "time": entry.get("time_s", 0.0),
                }
            )
    os.replace(tmp, path)


def batch_settings(config: BatchConfig) -> dict[str, object]:
    """The experiment knobs recorded in `state.json` so a run is reproducible."""
    return {
        "max_iterations": config.max_iterations,
        "context_mode": config.context_mode,
        "max_prompt_chars": config.max_prompt_chars,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "verify_timeout_s": config.verify_timeout_s,
        "difficulties": list(config.difficulties),
        "suites": list(config.suites),
        # v1 runs every task once; Stage C adds repetitions as separate batches.
        "repeats": 1,
    }


def run_batch(
    config: BatchConfig,
    *,
    client: LLMClient,
    dry_run: bool = False,
    echo: Callable[[str], None] = print,
) -> BatchRunResult:
    """Run every pending task, resuming from `<batch-dir>/state.json` when present."""
    batch_dir = Path(config.batch_root) / config.batch_id
    state_path = batch_dir / STATE_FILE
    state = load_state(state_path)
    state["batch_id"] = config.batch_id
    state.setdefault("created_at", now_iso())
    state["updated_at"] = now_iso()
    tasks_state: dict[str, dict[str, object]] = state["tasks"]  # type: ignore[assignment]

    # One batch id belongs to one provider/model, just like one settings object.
    # Analysis joins the CSV to state.json, which would otherwise have no model.
    provider = str(client.settings.provider)
    model = str(client.settings.model)
    previous_provider = state.get("provider")
    previous_model = state.get("model")
    if (previous_provider is not None and previous_provider != provider) or (
        previous_model is not None and previous_model != model
    ):
        raise ValueError(
            "batch was recorded for a different provider/model "
            f"({previous_provider}/{previous_model}); use a new --batch-id"
        )
    state["provider"] = provider
    state["model"] = model

    settings = batch_settings(config)
    previous = state.get("settings")
    if previous is not None and previous != settings:
        raise ValueError(
            "batch settings differ from the recorded state.json; "
            "use a new --batch-id instead of mixing experiments"
        )
    state["settings"] = settings

    selected = select_tasks(config.tasks_dir, config.difficulties, config.suites)
    if not selected:
        raise TaskError(f"no tasks found in {config.tasks_dir}")

    for task in selected:
        tasks_state.setdefault(
            task.name,
            {
                "name": task.name,
                "difficulty": task.difficulty,
                "suite": task.suite,
                "status": "pending",
                "claimed_success": None,
                "truly_correct": None,
                "iterations": 0,
                "tokens": 0,
                "requests": 0,
                "time_s": 0.0,
                "error_kind": None,
                "error": None,
                "run_dir": None,
                "updated_at": now_iso(),
            },
        )

    estimate = estimate_from_state(
        tasks_state,
        max_iterations=config.max_iterations,
        max_prompt_chars=config.max_prompt_chars,
        reply_reserve=client.reply_token_reserve,
        request_cap=client.settings.daily_request_cap,
        token_cap=client.settings.daily_token_cap,
    )
    echo(f"batch={config.batch_id} dir={batch_dir}")
    echo(
        f"provider={client.settings.provider} model={client.settings.model} "
        f"tasks={len(selected)}"
    )
    echo(format_estimate(estimate))
    skipped = sum(
        1
        for task in selected
        if str(tasks_state[task.name].get("status")) in COMPLETED_STATUSES
    )
    if skipped:
        echo(f"skipping {skipped} completed task(s)")

    save_state(state_path, state)
    write_results_csv(batch_dir / RESULTS_FILE, tasks_state)

    if dry_run:
        echo("dry run: no model requests sent")
        return BatchRunResult(
            batch_dir,
            estimate,
            tasks_state,
            selected=tuple(task.name for task in selected),
            dry_run=True,
        )

    paused = False
    pause_reason: str | None = None

    for task in selected:
        entry = tasks_state[task.name]
        if str(entry.get("status")) in COMPLETED_STATUSES:
            continue

        run_config = RunConfig(
            max_iterations=config.max_iterations,
            context_mode=config.context_mode,
            max_prompt_chars=config.max_prompt_chars,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            verify_timeout_s=config.verify_timeout_s,
            run_root=batch_dir / "runs",
        )
        echo(f"running {task.name} ({task.difficulty})")
        result = run_task(task, run_config, client=client)
        status = _status_for(result)

        entry.update(
            {
                "status": status,
                "claimed_success": result.claimed_success,
                "truly_correct": result.truly_correct,
                "iterations": result.iterations,
                "tokens": result.total_tokens,
                "requests": result.requests,
                "time_s": round(result.wall_time_s, 3),
                "error_kind": result.error_kind,
                "error": result.error,
                "run_dir": str(result.run_dir),
                "updated_at": now_iso(),
            }
        )
        _write_task_result(batch_dir / "tasks" / f"{task.name}.json", entry)
        save_state(state_path, state)
        write_results_csv(batch_dir / RESULTS_FILE, tasks_state)
        echo(
            f"  {status}: iterations={result.iterations} "
            f"tokens={result.total_tokens} requests={result.requests} "
            f"time={result.wall_time_s:.1f}s"
        )

        if status == PAUSE_STATUS:
            paused = True
            pause_reason = result.error or result.error_kind
            echo(f"pausing batch: {pause_reason}")
            break

    return BatchRunResult(
        batch_dir,
        estimate,
        tasks_state,
        selected=tuple(task.name for task in selected),
        paused=paused,
        pause_reason=pause_reason,
    )


def _status_for(result: RunResult) -> str:
    if result.passed:
        return "success"
    if result.error_kind in {"budget", "rate_limit"}:
        return PAUSE_STATUS
    if result.error_kind is not None:
        return ERROR_STATUS
    return "failed"


def _write_task_result(path: Path, entry: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(entry, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def _new_batch_id() -> str:
    return datetime.now().strftime("batch-%Y%m%d-%H%M%S")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the benchmark tasks in a resumable batch.")
    parser.add_argument("--batch-id", default=None, help="resume this batch instead of starting one")
    parser.add_argument("--tasks-dir", type=Path, default=DEFAULT_TASKS_DIR)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_BATCH_ROOT)
    parser.add_argument(
        "--difficulty",
        action="append",
        choices=DIFFICULTIES,
        default=[],
        help="only run this difficulty (repeatable)",
    )
    parser.add_argument(
        "--suite",
        action="append",
        choices=SUITES,
        default=[],
        help="only run this suite (repeatable)",
    )
    parser.add_argument("--max-iterations", type=int, default=DEFAULT_MAX_ITERATIONS)
    parser.add_argument("--context", choices=("fresh", "persistent"), default="fresh")
    parser.add_argument("--max-prompt-chars", type=int, default=DEFAULT_MAX_PROMPT_CHARS)
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--verify-timeout", type=float, default=None)
    parser.add_argument("--rpm", type=int, default=None, help="requests/minute pacing; 0 disables")
    parser.add_argument("--tpm", type=int, default=None, help="tokens/minute pacing; 0 disables")
    parser.add_argument("--dry-run", action="store_true", help="print the plan and estimate only")
    args = parser.parse_args(argv)

    try:
        config = BatchConfig(
            batch_id=args.batch_id or _new_batch_id(),
            tasks_dir=args.tasks_dir,
            batch_root=args.results_dir,
            difficulties=tuple(args.difficulty),
            suites=tuple(args.suite),
            max_iterations=args.max_iterations,
            context_mode=args.context,
            max_prompt_chars=args.max_prompt_chars,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            verify_timeout_s=args.verify_timeout,
        )
    except ValueError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    try:
        client = LLMClient.from_env(
            requests_per_minute=args.rpm or None,
            tokens_per_minute=args.tpm or None,
        )
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    try:
        result = run_batch(config, client=client, dry_run=args.dry_run)
    except TaskError as exc:
        print(f"task error: {exc}", file=sys.stderr)
        return 2

    if result.dry_run:
        return 0
    if result.paused:
        return 3
    statuses = [str(result.tasks[name].get("status")) for name in result.selected]
    if any(status != "success" for status in statuses):
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised through main() in tests
    raise SystemExit(main())
