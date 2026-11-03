"""Parse full-file replacement blocks from a model reply and apply them safely.

The model is asked for this format, one block per changed file:

    === FILE: relative/path.py ===
    <complete file contents>
    === END FILE ===

Full-file replacement is used instead of diffs because small free models follow
it far more reliably, and a whole-file write cannot half-apply a patch.

Anything that could escape the temporary workspace or weaken the verifier is
rejected before a single byte is written.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

START_MARKER = "=== FILE:"
END_MARKER = "=== END FILE ==="
START_RE = re.compile(r"^=== FILE:\s*(?P<path>.+?)\s*===$")
TESTS_DIR_NAME = "tests"
DRIVE_RE = re.compile(r"^[A-Za-z]:")


class EditRejected(ValueError):
    """Raised when a requested path is not allowed."""


@dataclass(frozen=True)
class Edit:
    path: str
    content: str


@dataclass(frozen=True)
class ParseResult:
    edits: tuple[Edit, ...]
    rejected: tuple[str, ...]


def parse_blocks(reply: str) -> ParseResult:
    """Extract edit blocks; report, rather than guess at, malformed ones."""
    edits: list[Edit] = []
    rejected: list[str] = []
    current_path: str | None = None
    buffer: list[str] = []

    def close(closed: bool) -> None:
        nonlocal current_path, buffer
        if current_path is None:
            return
        if not closed:
            rejected.append(f"{current_path}: missing '{END_MARKER}' (truncated reply?)")
        else:
            content = _clean_content(buffer)
            if not content.strip():
                rejected.append(f"{current_path}: empty file contents")
            else:
                edits.append(Edit(path=current_path, content=content))
        current_path = None
        buffer = []

    for line in reply.splitlines():
        stripped = line.strip()
        match = START_RE.match(stripped)
        if match:
            # A new marker implicitly closes an unterminated block; its content
            # is complete because the next block starts here.
            close(closed=True)
            current_path = match.group("path").strip()
            buffer = []
            continue
        if stripped == END_MARKER:
            close(closed=True)
            continue
        if current_path is not None:
            buffer.append(line)

    close(closed=False)
    return ParseResult(edits=tuple(edits), rejected=tuple(rejected))


def _clean_content(lines: list[str]) -> str:
    cleaned = list(lines)
    while cleaned and not cleaned[0].strip():
        cleaned.pop(0)
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()
    if len(cleaned) >= 2 and cleaned[0].lstrip().startswith("```") and cleaned[-1].strip() == "```":
        cleaned = cleaned[1:-1]
    text = "\n".join(cleaned)
    return text + "\n" if text else ""


def resolve_target(root: Path | str, rel_path: str) -> Path:
    """Map a model-supplied path to a file inside `root`, or raise `EditRejected`."""
    raw = rel_path.strip().strip("`")
    if not raw:
        raise EditRejected("empty path")
    if DRIVE_RE.match(raw):
        raise EditRejected("absolute path with a drive letter")
    posix = PurePosixPath(raw.replace("\\", "/"))
    if posix.is_absolute():
        raise EditRejected("absolute path")
    if ".." in posix.parts:
        raise EditRejected("path escapes the workspace")
    if not posix.parts:
        raise EditRejected("empty path")

    root_resolved = Path(root).resolve()
    target = (root_resolved / Path(*posix.parts)).resolve()
    if target == root_resolved:
        raise EditRejected("path is the workspace root")
    if not target.is_relative_to(root_resolved):
        raise EditRejected("path escapes the workspace")
    relative = target.relative_to(root_resolved)
    if relative.parts and relative.parts[0] == TESTS_DIR_NAME:
        raise EditRejected("tests/ is read-only; the verifier must not be edited")
    return target


def apply_edits(root: Path | str, edits: tuple[Edit, ...] | list[Edit]) -> tuple[list[str], list[str]]:
    """Validate every block first, then write. Returns (applied, rejected)."""
    root_path = Path(root)
    valid: list[tuple[Path, str, str]] = []
    rejected: list[str] = []

    for edit in edits:
        try:
            target = resolve_target(root_path, edit.path)
        except EditRejected as exc:
            rejected.append(f"{edit.path}: {exc}")
            continue
        valid.append((target, edit.path, edit.content))

    applied: list[str] = []
    for target, original, content in valid:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        applied.append(PurePosixPath(original.replace("\\", "/")).as_posix())

    return applied, rejected


def parse_and_apply(root: Path | str, reply: str) -> tuple[list[str], list[str]]:
    """Convenience: parse a reply and apply the allowed blocks."""
    parsed = parse_blocks(reply)
    applied, apply_rejects = apply_edits(root, parsed.edits)
    return applied, [*parsed.rejected, *apply_rejects]
