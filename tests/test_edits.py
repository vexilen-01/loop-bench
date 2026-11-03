from __future__ import annotations

from pathlib import Path

import pytest

from src.edits import EditRejected, apply_edits, parse_and_apply, parse_blocks, resolve_target


def wrap(path: str, body: str) -> str:
    return f"=== FILE: {path} ===\n{body}\n=== END FILE ===\n"


def test_parses_a_single_block() -> None:
    reply = "Here is the fix:\n" + wrap("mod.py", "def f():\n    return 1\n")

    result = parse_blocks(reply)

    assert result.rejected == ()
    assert len(result.edits) == 1
    assert result.edits[0].path == "mod.py"
    assert result.edits[0].content == "def f():\n    return 1\n"


def test_parses_multiple_blocks() -> None:
    reply = wrap("a.py", "A = 1") + "some prose\n" + wrap("pkg/b.py", "B = 2")

    result = parse_blocks(reply)

    assert [edit.path for edit in result.edits] == ["a.py", "pkg/b.py"]
    assert [edit.content for edit in result.edits] == ["A = 1\n", "B = 2\n"]


def test_rejects_a_truncated_block() -> None:
    reply = "=== FILE: mod.py ===\ndef f():\n    return 1\n"

    result = parse_blocks(reply)

    assert result.edits == ()
    assert "missing" in result.rejected[0]


def test_a_new_marker_implicitly_closes_the_previous_block() -> None:
    reply = "=== FILE: a.py ===\nA = 1\n=== FILE: b.py ===\nB = 2\n=== END FILE ===\n"

    result = parse_blocks(reply)

    assert [edit.path for edit in result.edits] == ["a.py", "b.py"]


def test_unwraps_one_code_fence() -> None:
    reply = wrap("mod.py", "```python\nA = 1\n```")

    result = parse_blocks(reply)

    assert result.edits[0].content == "A = 1\n"


def test_keeps_inner_fences() -> None:
    body = 'DOC = """\n```\nnot a fence pair\n```\n"""\nA = 1'
    reply = wrap("mod.py", body)

    assert parse_blocks(reply).edits[0].content == body + "\n"


def test_empty_block_is_rejected() -> None:
    result = parse_blocks(wrap("mod.py", "   "))

    assert result.edits == ()
    assert "empty" in result.rejected[0]


@pytest.mark.parametrize(
    "path",
    ["../escape.py", "/etc/passwd", "C:/Windows/evil.py", "pkg/../../escape.py", ""],
)
def test_resolve_rejects_escaping_paths(tmp_path: Path, path: str) -> None:
    with pytest.raises(EditRejected):
        resolve_target(tmp_path, path)


@pytest.mark.parametrize("path", ["tests/test_mod.py", "tests/nested/helper.py", "tests\\x.py"])
def test_resolve_rejects_test_files(tmp_path: Path, path: str) -> None:
    with pytest.raises(EditRejected, match="tests/"):
        resolve_target(tmp_path, path)


def test_resolve_normalises_backslashes(tmp_path: Path) -> None:
    target = resolve_target(tmp_path, "pkg\\mod.py")

    assert target == (tmp_path / "pkg" / "mod.py").resolve()


def test_apply_writes_files_and_creates_directories(tmp_path: Path) -> None:
    reply = wrap("pkg/new_mod.py", "X = 1") + wrap("mod.py", "Y = 2")

    applied, rejected = parse_and_apply(tmp_path, reply)

    assert sorted(applied) == ["mod.py", "pkg/new_mod.py"]
    assert rejected == []
    assert (tmp_path / "pkg" / "new_mod.py").read_text(encoding="utf-8") == "X = 1\n"
    assert (tmp_path / "mod.py").read_text(encoding="utf-8") == "Y = 2\n"


def test_apply_keeps_valid_blocks_and_rejects_escapes(tmp_path: Path) -> None:
    reply = wrap("../outside.py", "EVIL = 1") + wrap("mod.py", "GOOD = 1")

    applied, rejected = parse_and_apply(tmp_path, reply)

    assert applied == ["mod.py"]
    assert len(rejected) == 1
    assert not (tmp_path.parent / "outside.py").exists()


def test_apply_never_writes_tests(tmp_path: Path) -> None:
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    original = tests_dir / "test_mod.py"
    original.write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    applied, rejected = parse_and_apply(tmp_path, wrap("tests/test_mod.py", "def test_ok():\n    pass"))

    assert applied == []
    assert "read-only" in rejected[0]
    assert original.read_text(encoding="utf-8").endswith("assert True\n")


def test_apply_with_no_blocks_is_a_no_op(tmp_path: Path) -> None:
    applied, rejected = apply_edits(tmp_path, [])

    assert applied == []
    assert rejected == []
    assert list(tmp_path.iterdir()) == []
