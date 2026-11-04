"""Phase 0 smoke test: send one prompt, print the answer, append a JSONL log line.

Usage:
    python -m src.hello
    python -m src.hello --prompt "Say hello in five words" --max-tokens 50
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from src.config import ConfigError, REPO_ROOT
from src.llm import BudgetExceeded, LLMClient, LLMError

DEFAULT_PROMPT = "Reply with the single word: ok"
DEFAULT_LOG_PATH = REPO_ROOT / "results" / "phase0.jsonl"


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def build_record(client: LLMClient, prompt: str, response) -> dict[str, Any]:  # noqa: ANN001
    usage = client.tracker.usage(client.settings.provider)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provider": client.settings.provider,
        "model": response.model,
        "backend": getattr(client.backend, "name", "unknown"),
        "prompt": prompt,
        "response_chars": len(response.text),
        "prompt_tokens": response.prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "total_tokens": response.total_tokens,
        "latency_s": round(response.latency_s, 3),
        "attempts": response.attempts,
        "requests_today": usage.requests,
        "daily_request_cap": client.settings.daily_request_cap,
        "tokens_today": usage.total_tokens,
        "daily_token_cap": client.settings.daily_token_cap,
    }


def _rpm_arg(value: int | None) -> int | None:
    """`--rpm 0` means "no client-side pacing"."""
    return value or None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send one prompt to the configured provider.")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--rpm", type=int, default=None, help="requests/minute pacing; 0 disables")
    parser.add_argument("--tpm", type=int, default=None, help="tokens/minute pacing; 0 disables")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG_PATH)
    args = parser.parse_args(argv)

    try:
        client = LLMClient.from_env(
            requests_per_minute=_rpm_arg(args.rpm),
            tokens_per_minute=_rpm_arg(args.tpm),
        )
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    print(f"provider={client.settings.provider} model={client.settings.model}")
    print(f"backend={getattr(client.backend, 'name', 'unknown')}")
    print(
        f"daily_cap={client.settings.daily_request_cap} "
        f"(from {client.settings.daily_request_cap_source}) "
        f"daily_token_cap={_format_token_cap(client)} "
        f"(from {client.settings.daily_token_cap_source}) "
        f"rpm={client.requests_per_minute or 'off'} "
        f"tpm={client.tokens_per_minute or 'off'}"
    )

    try:
        response = client.chat(
            [{"role": "user", "content": args.prompt}],
            temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
    except BudgetExceeded as exc:
        print(f"cap reached: {exc}", file=sys.stderr)
        return 3
    except LLMError as exc:
        print(f"request failed: {exc}", file=sys.stderr)
        return 1

    usage = client.tracker.usage(client.settings.provider)
    print("--- response ---")
    print(response.text)
    print("--- usage ---")
    print(
        f"tokens in/out/total={response.prompt_tokens}/{response.completion_tokens}/"
        f"{response.total_tokens} latency={response.latency_s:.2f}s attempts={response.attempts} "
        f"requests_today={usage.requests}"
        f"/{client.settings.daily_request_cap} tokens_today={usage.total_tokens}"
        f"/{_format_token_cap(client)}"
    )

    record = build_record(client, args.prompt, response)
    append_jsonl(args.log, record)
    print(f"logged to {args.log}")
    return 0


def _format_token_cap(client: LLMClient) -> str:
    cap = client.settings.daily_token_cap
    return "off" if cap is None else str(cap)


if __name__ == "__main__":
    raise SystemExit(main())
