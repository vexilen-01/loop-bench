"""Print the Stage C repeat commands and audit existing repeat batches.

The repeat design is one batch per (model, repeat). Batch ids have the form
`v2-<model>-r<i>` and every batch uses the same settings; only the id changes.
`--verify` checks that the batches on disk agree on settings and that no repeat
is missing. `pilot-*` batches are deliberately excluded: they belong to the
earlier pilot schema and are not part of Stage C.

Run from anywhere:

    python scripts/phase3_plan.py
    python scripts/phase3_plan.py --repeats 10 --day-size 5
    python scripts/phase3_plan.py --verify
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

REPO = Path(__file__).resolve().parents[1]

DEFAULT_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
DEFAULT_REPEATS = 10
DEFAULT_DAY_SIZE = 5
PILOT_PREFIX = "pilot-"
REPEAT_PREFIX = "v2-"


def model_slug(model: str) -> str:
    return model.rsplit("/", 1)[-1]


def batch_id(model: str, repeat: int) -> str:
    return f"{REPEAT_PREFIX}{model_slug(model)}-r{repeat}"


def _command_block(model: str, repeats: Sequence[int]) -> str:
    lines = [
        f'$env:MODEL = "{model}"',
        f"foreach ($i in {repeats[0]}..{repeats[-1]}) {{",
        "  .\\.venv\\Scripts\\python.exe -m src.batch `",
        "    --suite staged `",
        "    --temperature 0.7 `",
        "    --max-iterations 5 `",
        "    --context fresh `",
        "    --rpm 30 `",
        "    --tpm 8000 `",
        f'    --batch-id "{REPEAT_PREFIX}{model_slug(model)}-r$i"',
        "  if ($LASTEXITCODE -ne 0) { break }",
        "}",
    ]
    return "\n".join(lines)


def render_commands(
    models: Sequence[str] = DEFAULT_MODELS,
    *,
    repeats: int = DEFAULT_REPEATS,
    day_size: int = DEFAULT_DAY_SIZE,
) -> str:
    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    if day_size < 1:
        raise ValueError("day_size must be >= 1")
    blocks = ['$env:PROVIDER = "groq"']
    for day, start in enumerate(range(1, repeats + 1, day_size), start=1):
        stop = min(start + day_size - 1, repeats)
        blocks.append(f"# Day {day} - repeats {start}-{stop}")
        for model in models:
            blocks.append(_command_block(model, list(range(start, stop + 1))))
    return "\n\n".join(blocks) + "\n"


def _load_state(path: Path) -> dict[str, object]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def repeat_batches(results_dir: Path) -> dict[str, dict[str, object]]:
    """Stage C batches only: `v2-*`, never `pilot-*`."""
    batches: dict[str, dict[str, object]] = {}
    if not results_dir.is_dir():
        return batches
    for path in sorted(results_dir.iterdir()):
        if not path.is_dir():
            continue
        if path.name.startswith(PILOT_PREFIX):
            continue
        if not path.name.startswith(REPEAT_PREFIX):
            continue
        batches[path.name] = _load_state(path / "state.json")
    return batches


def verify_batches(results_dir: Path, *, expected_repeats: int) -> tuple[bool, list[str]]:
    batches = repeat_batches(results_dir)
    messages: list[str] = []
    if not batches:
        return False, [f"no {REPEAT_PREFIX}* batches under {results_dir}"]

    by_model: dict[str, dict[str, object]] = {}
    problems: list[str] = []
    for name, state in batches.items():
        model = str(state.get("model") or "")
        if not model:
            problems.append(f"{name}: state.json has no model")
            continue
        by_model.setdefault(model, {})[name] = state.get("settings")

    for model, entries in sorted(by_model.items()):
        settings = list(entries.values())
        if any(item != settings[0] for item in settings[1:]):
            problems.append(f"{model}: batches disagree on settings")
        found = {
            int(name.rsplit("-r", 1)[-1])
            for name in entries
            if name.rsplit("-r", 1)[-1].isdigit()
        }
        missing = sorted(set(range(1, expected_repeats + 1)) - found)
        if missing:
            problems.append(f"{model}: missing repeats {missing}")
        messages.append(f"{model}: {len(entries)} batch(es), repeats {sorted(found)}")

    pilot = [
        path.name
        for path in results_dir.iterdir()
        if path.is_dir() and path.name.startswith(PILOT_PREFIX)
    ] if results_dir.is_dir() else []
    if pilot:
        messages.append(f"ignored {len(pilot)} pilot-* batch(es)")
    return not problems, messages + problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS)
    parser.add_argument("--day-size", type=int, default=DEFAULT_DAY_SIZE)
    parser.add_argument(
        "--model", action="append", dest="models", default=[], help="model id (repeatable)"
    )
    parser.add_argument("--results-dir", type=Path, default=REPO / "results" / "batches")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="check existing v2-* batches instead of printing commands",
    )
    args = parser.parse_args(argv)

    if args.verify:
        ok, messages = verify_batches(args.results_dir, expected_repeats=args.repeats)
        for message in messages:
            print(message)
        return 0 if ok else 1

    print(
        render_commands(
            tuple(args.models) or DEFAULT_MODELS,
            repeats=args.repeats,
            day_size=args.day_size,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
