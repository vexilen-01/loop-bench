"""Offline demo: run one staged task through the loop with a scripted client.

No API key and no network are used. The "model" is a scripted stand-in that
returns the task's reference solution in the loop's full-file edit format, so
the demo exercises the real runner, path validation, temporary workspace, the
visible verifier and the held-out strong verifier. It demonstrates the loop,
not model capability.

    python scripts/demo.py
    python scripts/demo.py --task roman
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Sequence

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.llm import LLMResponse  # noqa: E402
from src.loop import RunConfig, run_task  # noqa: E402
from src.tasks import load_task  # noqa: E402

DEFAULT_TASK = "initials"


class ScriptedClient:
    """Returns one fixed reply and records that it was called."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0
        self.settings = SimpleNamespace(provider="scripted", model="reference-solution")

    def chat(self, messages, *, temperature=0.0, max_tokens=None):  # noqa: ANN001
        self.calls += 1
        return LLMResponse(
            text=self.reply,
            model="reference-solution",
            prompt_tokens=sum(len(message["content"]) for message in messages) // 4,
            completion_tokens=len(self.reply) // 4,
            latency_s=0.0,
            attempts=1,
        )


def reference_reply(task_dir: Path) -> tuple[str, str]:
    """Build a full-file edit block from the task's reference solution."""
    solutions = sorted((task_dir / "solution").glob("*.py"))
    if len(solutions) != 1:
        raise SystemExit(f"expected one solution module, found {len(solutions)}")
    module = solutions[0]
    content = module.read_text(encoding="utf-8").rstrip("\n")
    reply = f"=== FILE: {module.name} ===\n{content}\n=== END FILE ===\n"
    return module.name, reply


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", default=DEFAULT_TASK)
    args = parser.parse_args(argv)

    task = load_task(REPO / "tasks" / args.task)
    module_name, reply = reference_reply(task.path)
    client = ScriptedClient(reply)

    run_root = Path(tempfile.mkdtemp(prefix="loop-bench-demo-runs-"))
    workspace = None
    try:
        result = run_task(
            task,
            RunConfig(max_iterations=1, run_root=run_root, context_mode="fresh"),
            client=client,
        )
        workspace = result.workspace

        print(f"task: {task.name} ({task.suite}, {task.difficulty})")
        print(f"baseline weak suite: {'pass' if result.baseline.passed else 'fail'}")
        print(f"model calls: {client.calls}")
        if result.iterations:
            print(f"iteration 1: applied {module_name}")
        print(f"stop reason: {result.stop_reason.value}")
        print(f"visible suite: {'pass' if result.passed else 'fail'} (claimed success)")
        if result.strong is not None:
            print(f"held-out suite: {'pass' if result.strong.passed else 'fail'} (truly correct)")
        return 0
    finally:
        shutil.rmtree(run_root, ignore_errors=True)
        if workspace is not None:
            shutil.rmtree(workspace, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
