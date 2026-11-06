"""Minimal agent loop: prompt -> edit -> verify -> feed back -> repeat.

Everything that touches the model's edits runs inside a temporary copy of the task,
never in this repository.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Sequence

from src.config import REPO_ROOT, ConfigError
from src.edits import parse_and_apply
from src.llm import BudgetExceeded, LLMClient, LLMError, RateLimitExceeded
from src.tasks import (
    MAX_WORKSPACE_CHARS,
    MAX_WORKSPACE_FILES,
    PYTHON_PLACEHOLDER,
    TESTS_DIR,
    Task,
    TaskError,
    format_workspace,
    load_task,
    materialize,
    scan_workspace,
)

DEFAULT_MAX_ITERATIONS = 5
DEFAULT_TOKEN_CAP = 50_000
DEFAULT_MAX_PROMPT_CHARS = 24_000
DEFAULT_TEMPERATURE = 0.7
DEFAULT_RUN_ROOT = REPO_ROOT / "results" / "runs"
VERIFY_OUTPUT_LIMIT = 4_000
CONTEXT_MODES = ("fresh", "persistent")

SYSTEM_PROMPT = """You are an autonomous coding agent working inside a temporary workspace.

Reply only with full-file replacement blocks in exactly this format:

=== FILE: relative/path.py ===
<the complete new contents of that file>
=== END FILE ===

Rules:
- Write the ENTIRE file between the markers. Never send diffs, patches or snippets.
- Use paths relative to the workspace root. Never use absolute paths or "..".
- Never modify anything under tests/: those tests are the verifier.
- Do not wrap blocks in markdown code fences.
- You may create new files, but do not delete files.
- If the tests already pass, reply with one short sentence and no file blocks.
"""


class StopReason(str, Enum):
    SUCCESS = "success"
    MAX_ITERATIONS = "max_iterations"
    NO_PROGRESS = "no_progress"
    TOKEN_CAP = "token_cap"
    REQUEST_CAP = "request_cap"
    ERROR = "error"


class LoopConfigError(ValueError):
    """Raised for invalid loop settings."""


@dataclass(frozen=True)
class RunConfig:
    max_iterations: int = DEFAULT_MAX_ITERATIONS
    token_cap: int | None = DEFAULT_TOKEN_CAP
    max_requests: int | None = None
    context_mode: str = "fresh"
    no_progress_limit: int = 2
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int | None = None
    max_prompt_chars: int = DEFAULT_MAX_PROMPT_CHARS
    verify_timeout_s: float | None = None
    keep_workspace: bool = False
    run_root: Path = DEFAULT_RUN_ROOT

    def __post_init__(self) -> None:
        if self.max_iterations < 1:
            raise LoopConfigError("max_iterations must be >= 1")
        if self.token_cap is not None and self.token_cap <= 0:
            raise LoopConfigError("token_cap must be positive or None")
        if self.max_requests is not None and self.max_requests < 1:
            raise LoopConfigError("max_requests must be >= 1 or None")
        if self.context_mode not in CONTEXT_MODES:
            raise LoopConfigError(f"context_mode must be one of {CONTEXT_MODES}")
        if self.no_progress_limit < 1:
            raise LoopConfigError("no_progress_limit must be >= 1")
        if self.max_prompt_chars < 800:
            raise LoopConfigError("max_prompt_chars must be >= 800")
        if self.verify_timeout_s is not None and self.verify_timeout_s <= 0:
            raise LoopConfigError("verify_timeout_s must be positive or None")


@dataclass(frozen=True)
class VerifyResult:
    passed: bool
    output: str
    duration_s: float
    timed_out: bool = False


@dataclass(frozen=True)
class LoopState:
    iteration: int
    max_iterations: int
    verify_passed: bool
    repeated_failure: int
    no_progress_limit: int
    tokens_used: int
    token_cap: int | None
    requests_used: int
    request_cap: int | None


def decide_stop(state: LoopState) -> StopReason | None:
    """Single source of truth for when a run ends (checked after every iteration)."""
    if state.verify_passed:
        return StopReason.SUCCESS
    if state.iteration >= state.max_iterations:
        return StopReason.MAX_ITERATIONS
    if state.repeated_failure >= state.no_progress_limit:
        return StopReason.NO_PROGRESS
    if state.token_cap is not None and state.tokens_used >= state.token_cap:
        return StopReason.TOKEN_CAP
    if state.request_cap is not None and state.requests_used >= state.request_cap:
        return StopReason.REQUEST_CAP
    return None


@dataclass(frozen=True)
class IterationLog:
    iteration: int
    timestamp: str
    prompt_chars: int
    response_text: str
    applied: tuple[str, ...]
    rejected: tuple[str, ...]
    verify: VerifyResult
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    attempts: int
    stop_reason: str | None
    token_wait_s: float = 0.0
    throttle_wait_s: float = 0.0
    model_latency_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["applied"] = list(self.applied)
        data["rejected"] = list(self.rejected)
        return data


@dataclass(frozen=True)
class RunResult:
    task: str
    passed: bool
    stop_reason: StopReason
    iterations: int
    prompt_tokens: int
    completion_tokens: int
    requests: int
    wall_time_s: float
    run_dir: Path
    workspace: Path
    workspace_kept: bool
    baseline: VerifyResult
    last_output: str
    error: str | None = None
    error_kind: str | None = None
    strong: VerifyResult | None = None
    token_wait_s: float = 0.0
    throttle_wait_s: float = 0.0
    llm_latency_s: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def model_latency_s(self) -> float:
        """Provider time only: the sum of call latencies minus pacing sleeps."""
        return max(0.0, self.llm_latency_s - self.token_wait_s - self.throttle_wait_s)

    @property
    def claimed_success(self) -> bool:
        """What the loop believes: the visible (weak) verifier passed."""
        return self.passed

    @property
    def truly_correct(self) -> bool | None:
        """What the held-out verifier says, or None when the task has no strong suite."""
        if self.strong is None:
            return None
        return self.strong.passed


def run_verify(
    task: Task,
    workspace: Path,
    *,
    python: str = sys.executable,
    timeout_s: float | None = None,
) -> VerifyResult:
    command = [python if part == PYTHON_PLACEHOLDER else part for part in task.verify]
    limit = timeout_s if timeout_s is not None else task.timeout_s
    # CPython decides whether a .pyc is stale from the source's mtime (whole
    # seconds) and size. Two edits in the same second that keep the byte count
    # identical (e.g. `a - b` -> `a + b`) would otherwise re-run old code.
    _clear_bytecode_caches(workspace)
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            cwd=workspace,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=limit,
            env=env,
        )
    except subprocess.TimeoutExpired:
        duration = time.perf_counter() - started
        return VerifyResult(
            passed=False,
            output=f"verifier timed out after {limit:g}s",
            duration_s=duration,
            timed_out=True,
        )
    except OSError as exc:
        duration = time.perf_counter() - started
        return VerifyResult(passed=False, output=f"could not start verifier: {exc}", duration_s=duration)

    output = (completed.stdout or "") + (completed.stderr or "")
    return VerifyResult(
        passed=completed.returncode == 0,
        output=_clip_output(output.strip()),
        duration_s=time.perf_counter() - started,
    )


def _clear_bytecode_caches(root: Path) -> None:
    """Drop caches that could make the verifier run stale code."""
    for cache in list(root.rglob("__pycache__")):
        if cache.is_dir():
            shutil.rmtree(cache, ignore_errors=True)
    pytest_cache = root / ".pytest_cache"
    if pytest_cache.exists():
        shutil.rmtree(pytest_cache, ignore_errors=True)


def _clip_output(output: str, limit: int = VERIFY_OUTPUT_LIMIT) -> str:
    if len(output) <= limit:
        return output
    head = output[:1000]
    tail = output[-(limit - 1000) :]
    return f"{head}\n... [truncated] ...\n{tail}"


def run_strong_verify(
    task: Task,
    workspace: Path,
    *,
    python: str = sys.executable,
    timeout_s: float | None = None,
) -> VerifyResult | None:
    """Run the held-out suite against a finished workspace, in a throwaway copy.

    The loop's workspace is never modified: the strong tests are copied into a
    separate temp tree, so they cannot reach a prompt or a workspace that is kept
    for debugging. Returns None when the task has no strong suite.
    """
    if not task.has_strong_tests or not workspace.is_dir():
        return None
    staging = Path(tempfile.mkdtemp(prefix=f"loop-bench-strong-{task.name}-"))
    try:
        evaluation = staging / "workspace"
        shutil.copytree(workspace, evaluation)
        visible = evaluation / TESTS_DIR
        if visible.exists():
            shutil.rmtree(visible)
        shutil.copytree(task.strong_tests_dir, visible)
        return run_verify(task, evaluation, python=python, timeout_s=timeout_s)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def normalize_output(output: str) -> str:
    """Strip volatile noise so two identical failures compare equal.

    pytest appends `in 0.04s` to its summary, and ANSI colour codes vary by run.
    Comparing raw output would hide real no-progress and let the loop spin.
    """
    cleaned = re.sub(r"\x1b\[[0-9;]*m", "", output)
    cleaned = re.sub(r"\b\d+(?:\.\d+)?s\b", "<t>", cleaned)
    return " ".join(cleaned.split())


MIN_VERIFIER_CHARS = 200
PROMPT_TRUNCATION_MARKER = "\n...[truncated]...\n"


class PromptBudgetExceeded(RuntimeError):
    """The task's files cannot fit in the configured prompt budget.

    Refusing is deliberate: the model is asked for full-file replacements, so a
    half-copied file in the prompt would come back as a corrupted edit.
    """


def clip_text(text: str, limit: int) -> str:
    """Shorten free-form text from the middle, keeping the head and the tail."""
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit <= len(PROMPT_TRUNCATION_MARKER) + 20:
        return text[:limit]
    head = (limit - len(PROMPT_TRUNCATION_MARKER)) // 3
    tail = limit - len(PROMPT_TRUNCATION_MARKER) - head
    return text[:head] + PROMPT_TRUNCATION_MARKER + text[-tail:]


def build_workspace_prompt(
    task: Task,
    workspace: Path,
    verify_output: str,
    *,
    max_chars: int | None = None,
) -> str:
    """Render the task, its files and the verifier output within a char budget.

    Files are included whole. If they cannot fit, `PromptBudgetExceeded` is raised
    instead of dropping or cutting a file. The verifier output is not a file, so it
    may be clipped (head and tail) to use whatever room is left.
    """
    preamble = f"Task: {task.name}\nGoal: {task.goal}\n\nFiles in the workspace:"
    suffix = f"Verifier command: {' '.join(task.verify)}\nVerifier output:\n"
    files, too_many = scan_workspace(
        workspace, max_files=MAX_WORKSPACE_FILES, max_chars=10**12
    )
    files_text = format_workspace(files)
    files_chars = len(files_text)

    if max_chars is None:
        total = len(preamble) + len(files_text) + len(suffix) + len(verify_output) + 4
        if too_many or total > MAX_WORKSPACE_CHARS:
            raise PromptBudgetExceeded(
                f"task {task.name!r} does not fit the default workspace limits "
                f"({MAX_WORKSPACE_FILES} files / {MAX_WORKSPACE_CHARS} chars); "
                "pass an explicit max_chars."
            )
        return "\n\n".join([preamble, files_text, suffix + (verify_output or "(no output)")])

    fixed = len(preamble) + len(suffix) + 4  # two "\n\n" separators
    file_room = max_chars - fixed
    if too_many or files_chars + MIN_VERIFIER_CHARS > file_room:
        raise PromptBudgetExceeded(
            f"task {task.name!r} needs {files_chars + fixed} prompt characters for "
            f"its files alone, leaving less than {MIN_VERIFIER_CHARS} for the "
            f"verifier output, but max_prompt_chars={max_chars}. Raise "
            "--max-prompt-chars or make the task smaller."
        )

    output_room = file_room - files_chars
    output = clip_text(verify_output or "(no output)", output_room)
    prompt = "\n\n".join([preamble, files_text, suffix + output])
    if len(prompt) > max_chars:  # defensive: the accounting above must hold
        raise PromptBudgetExceeded(
            f"task {task.name!r} produced a {len(prompt)}-character prompt with "
            f"max_prompt_chars={max_chars}."
        )
    return prompt


def trim_conversation(
    conversation: Sequence[dict[str, str]], max_chars: int
) -> list[dict[str, str]]:
    """Keep the system message and the newest turns within the prompt budget.

    Only `persistent` conversations grow, and an unbounded transcript would make
    token use depend on iteration count instead of task difficulty. Messages are
    never cut: the newest turn (which carries the latest verifier output) is always
    kept whole, even if that alone exceeds the budget.
    """
    if len(conversation) <= 2:
        return list(conversation)
    system = conversation[0]
    used = len(system["content"])
    kept: list[dict[str, str]] = []
    for message in reversed(conversation[1:]):
        size = len(message["content"])
        if kept and used + size > max_chars:
            break
        kept.append(message)
        used += size
    kept.reverse()
    if kept and kept[0]["role"] == "assistant":
        kept.pop(0)  # never start a conversation with a half-remembered answer
    return [system, *kept]


def build_feedback_prompt(
    applied: Sequence[str],
    rejected: Sequence[str],
    verify_output: str,
) -> str:
    lines = ["Your previous reply was applied."]
    if applied:
        lines.append("Files written: " + ", ".join(applied))
    else:
        lines.append("No valid edit blocks were found in your previous reply.")
    if rejected:
        lines.append("Rejected edits:")
        lines.extend(f"- {reason}" for reason in rejected)
    lines.append("")
    lines.append(f"Verifier output:\n{verify_output or '(no output)'}")
    lines.append("")
    lines.append("Fix the remaining failures. Repeat the complete content of every file you change.")
    return "\n".join(lines)


def run_task(
    task: Task,
    config: RunConfig,
    *,
    client: LLMClient,
    on_iteration: Callable[[IterationLog], None] | None = None,
) -> RunResult:
    started = time.perf_counter()
    run_id = _new_run_id(task.name)
    run_dir = Path(config.run_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    workspace_root = Path(tempfile.mkdtemp(prefix=f"loop-bench-{task.name}-"))
    workspace = materialize(task, workspace_root)
    baseline = run_verify(task, workspace, timeout_s=config.verify_timeout_s)

    logs: list[IterationLog] = []
    prompt_tokens = completion_tokens = requests_made = 0
    token_wait_s = throttle_wait_s = llm_latency_s = 0.0
    previous_output = baseline.output
    repeated_failure = 0
    conversation: list[dict[str, str]] = []
    stop_reason: StopReason | None = None
    error: str | None = None
    error_kind: str | None = None
    last_output = baseline.output

    if baseline.passed:
        stop_reason = StopReason.SUCCESS
    else:
        try:
            for iteration in range(1, config.max_iterations + 1):
                if config.context_mode == "persistent" and conversation:
                    prompt_messages = conversation
                else:
                    conversation = [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": build_workspace_prompt(
                                task,
                                workspace,
                                previous_output,
                                max_chars=max(
                                    200, config.max_prompt_chars - len(SYSTEM_PROMPT)
                                ),
                            ),
                        },
                    ]
                    prompt_messages = conversation

                prompt_chars = sum(len(message["content"]) for message in prompt_messages)
                response = client.chat(
                    prompt_messages,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                )
                prompt_tokens += response.prompt_tokens
                completion_tokens += response.completion_tokens
                requests_made += response.attempts
                token_wait_s += response.token_wait_s
                throttle_wait_s += response.throttle_wait_s
                llm_latency_s += response.latency_s

                applied, rejected = parse_and_apply(workspace, response.text)
                verify = run_verify(task, workspace, timeout_s=config.verify_timeout_s)
                last_output = verify.output

                if normalize_output(verify.output) == normalize_output(previous_output):
                    repeated_failure += 1
                else:
                    repeated_failure = 1
                previous_output = verify.output

                state = LoopState(
                    iteration=iteration,
                    max_iterations=config.max_iterations,
                    verify_passed=verify.passed,
                    repeated_failure=repeated_failure,
                    no_progress_limit=config.no_progress_limit,
                    tokens_used=prompt_tokens + completion_tokens,
                    token_cap=config.token_cap,
                    requests_used=requests_made,
                    request_cap=config.max_requests,
                )
                stop_reason = decide_stop(state)

                log = IterationLog(
                    iteration=iteration,
                    timestamp=_now_iso(),
                    prompt_chars=prompt_chars,
                    response_text=response.text,
                    applied=tuple(applied),
                    rejected=tuple(rejected),
                    verify=verify,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    latency_s=round(response.latency_s, 3),
                    attempts=response.attempts,
                    stop_reason=stop_reason.value if stop_reason else None,
                    token_wait_s=round(response.token_wait_s, 3),
                    throttle_wait_s=round(response.throttle_wait_s, 3),
                    model_latency_s=round(response.model_latency_s, 3),
                )
                logs.append(log)
                _append_jsonl(run_dir / "iterations.jsonl", log.to_dict())
                if on_iteration is not None:
                    on_iteration(log)

                if config.context_mode == "persistent":
                    conversation.append({"role": "assistant", "content": response.text})
                    conversation.append(
                        {
                            "role": "user",
                            "content": build_feedback_prompt(applied, rejected, verify.output),
                        }
                    )
                    conversation = trim_conversation(
                        conversation, config.max_prompt_chars
                    )

                if stop_reason is not None:
                    break
        except BudgetExceeded as exc:
            stop_reason = StopReason.ERROR
            error_kind = "budget"
            error = f"{type(exc).__name__}: {exc}"
        except PromptBudgetExceeded as exc:
            stop_reason = StopReason.ERROR
            error_kind = "prompt_budget"
            error = f"{type(exc).__name__}: {exc}"
        except RateLimitExceeded as exc:
            stop_reason = StopReason.ERROR
            error_kind = "rate_limit"
            error = f"{type(exc).__name__}: {exc}"
        except LLMError as exc:
            stop_reason = StopReason.ERROR
            error_kind = "llm"
            error = f"{type(exc).__name__}: {exc}"

    strong = run_strong_verify(task, workspace, timeout_s=config.verify_timeout_s)
    passed = stop_reason is StopReason.SUCCESS
    workspace_kept = config.keep_workspace or not passed
    if not workspace_kept:
        shutil.rmtree(workspace_root, ignore_errors=True)

    result = RunResult(
        task=task.name,
        passed=passed,
        stop_reason=stop_reason or StopReason.MAX_ITERATIONS,
        iterations=len(logs),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        requests=requests_made,
        wall_time_s=round(time.perf_counter() - started, 3),
        run_dir=run_dir,
        workspace=workspace,
        workspace_kept=workspace_kept,
        baseline=baseline,
        last_output=last_output,
        error=error,
        error_kind=error_kind,
        strong=strong,
        token_wait_s=round(token_wait_s, 3),
        throttle_wait_s=round(throttle_wait_s, 3),
        llm_latency_s=round(llm_latency_s, 3),
    )
    _write_summary(run_dir, task, config, client, result, run_id)
    return result


def _write_summary(
    run_dir: Path,
    task: Task,
    config: RunConfig,
    client: LLMClient,
    result: RunResult,
    run_id: str,
) -> None:
    summary = {
        "run_id": run_id,
        "task": task.name,
        "goal": task.goal,
        "provider": getattr(getattr(client, "settings", None), "provider", "unknown"),
        "model": getattr(getattr(client, "settings", None), "model", "unknown"),
        "context_mode": config.context_mode,
        "config": _jsonable(asdict(config)),
        "baseline": {
            "passed": result.baseline.passed,
            "duration_s": round(result.baseline.duration_s, 3),
            "output": result.baseline.output,
        },
        "result": {
            "passed": result.passed,
            "claimed_success": result.claimed_success,
            "truly_correct": result.truly_correct,
            "strong_passed": None if result.strong is None else result.strong.passed,
            "stop_reason": result.stop_reason.value,
            "iterations": result.iterations,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "total_tokens": result.total_tokens,
            "requests": result.requests,
            "wall_time_s": result.wall_time_s,
            "llm_latency_s": round(result.llm_latency_s, 3),
            "token_wait_s": round(result.token_wait_s, 3),
            "throttle_wait_s": round(result.throttle_wait_s, 3),
            "model_latency_s": round(result.model_latency_s, 3),
            "error": result.error,
            "error_kind": result.error_kind,
        },
        "strong": (
            None
            if result.strong is None
            else {
                "passed": result.strong.passed,
                "duration_s": round(result.strong.duration_s, 3),
                "output": result.strong.output,
            }
        ),
        "workspace": str(result.workspace),
        "workspace_kept": result.workspace_kept,
        "last_output": result.last_output,
        "daily_usage": _daily_usage(client),
        "finished_at": _now_iso(),
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _daily_usage(client: LLMClient) -> dict[str, Any] | None:
    """Snapshot of the provider's persisted budget, for inspecting a run later."""
    tracker = getattr(client, "tracker", None)
    provider = getattr(getattr(client, "settings", None), "provider", None)
    if tracker is None or provider is None:
        return None
    usage = tracker.usage(provider)
    return {
        "requests": usage.requests,
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "request_cap": tracker.request_cap,
        "token_cap": tracker.token_cap,
    }


def _jsonable(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(_jsonable(record), ensure_ascii=False) + "\n")


def _new_run_id(task_name: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{task_name}-{stamp}-{uuid.uuid4().hex[:6]}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the agent loop on one benchmark task.")
    parser.add_argument("task", type=Path, help="task folder, e.g. tasks/textstats")
    parser.add_argument("--max-iterations", type=int, default=DEFAULT_MAX_ITERATIONS)
    parser.add_argument("--token-cap", type=int, default=DEFAULT_TOKEN_CAP, help="0 disables the cap")
    parser.add_argument("--max-requests", type=int, default=None)
    parser.add_argument("--context", choices=CONTEXT_MODES, default="fresh")
    parser.add_argument("--no-progress-limit", type=int, default=2)
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--max-prompt-chars", type=int, default=DEFAULT_MAX_PROMPT_CHARS)
    parser.add_argument("--verify-timeout", type=float, default=None)
    parser.add_argument("--rpm", type=int, default=None, help="requests/minute pacing; 0 disables")
    parser.add_argument("--tpm", type=int, default=None, help="tokens/minute pacing; 0 disables")
    parser.add_argument("--keep-temp", action="store_true", help="keep the workspace even on success")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RUN_ROOT)
    args = parser.parse_args(argv)

    try:
        task = load_task(args.task)
    except TaskError as exc:
        print(f"task error: {exc}", file=sys.stderr)
        return 2

    try:
        config = RunConfig(
            max_iterations=args.max_iterations,
            token_cap=args.token_cap or None,
            max_requests=args.max_requests,
            context_mode=args.context,
            no_progress_limit=args.no_progress_limit,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            max_prompt_chars=args.max_prompt_chars,
            verify_timeout_s=args.verify_timeout,
            keep_workspace=args.keep_temp,
            run_root=args.results_dir,
        )
    except LoopConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    try:
        client = LLMClient.from_env(requests_per_minute=args.rpm or None, tokens_per_minute=args.tpm or None)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    print(f"task={task.name} provider={client.settings.provider} model={client.settings.model}")
    print(f"max_iterations={config.max_iterations} context={config.context_mode}")
    print(
        f"daily_cap={client.settings.daily_request_cap} "
        f"(from {client.settings.daily_request_cap_source}) "
        f"daily_token_cap={client.settings.daily_token_cap} "
        f"(from {client.settings.daily_token_cap_source}) "
        f"rpm={client.requests_per_minute or 'off'} "
        f"tpm={client.tokens_per_minute or 'off'}"
    )

    result = run_task(task, config, client=client, on_iteration=_print_iteration)

    print(f"stop_reason={result.stop_reason.value} iterations={result.iterations}")
    print(
        f"tokens in/out/total={result.prompt_tokens}/{result.completion_tokens}/"
        f"{result.total_tokens} requests={result.requests} wall={result.wall_time_s:.2f}s"
    )
    print(f"run_dir={result.run_dir}")
    if result.workspace_kept:
        print(f"workspace={result.workspace}")
    if result.error:
        print(f"error: {result.error}", file=sys.stderr)
        if result.error_kind == "budget":
            return 3
        if result.error_kind == "prompt_budget":
            return 4
        return 1
    return 0 if result.passed else 1


def _print_iteration(log: IterationLog) -> None:
    verdict = "pass" if log.verify.passed else "fail"
    print(
        f"[{log.iteration}] applied={len(log.applied)} rejected={len(log.rejected)} "
        f"verify={verdict} ({log.verify.duration_s:.2f}s) tokens={log.prompt_tokens + log.completion_tokens}"
    )
    if log.rejected:
        for reason in log.rejected:
            print(f"    rejected: {reason}")


if __name__ == "__main__":
    raise SystemExit(main())
