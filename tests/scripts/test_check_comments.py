import os
import subprocess
from pathlib import Path

import pytest

from scripts.check_comments import checker, main

SHA = "0123456789abcdef0123456789abcdef01234567"
DIGEST = "sha256:" + "a" * 64


@pytest.mark.parametrize(
    ("name", "text", "lines"),
    [
        ("a.py", "x = 1  # why\n", [1]),
        ("a.py", "#!/usr/bin/env python3\nx = 1\n", []),
        ("a.py", "x = 1\n#!/not/a/shebang\n", [2]),
        ("a.py", "import os  # noqa: F401\n", [1]),
        ("a.py", "x: int = f()  # type: ignore\n", [1]),
        ("a.py", '"""Module."""\n', [1]),
        ("a.py", 'def f():\n    """Doc."""\n', [2]),
        ("a.py", 'class A:\n    """Doc."""\n', [2]),
        ("a.py", 'x = "# not a comment"\n', []),
        ("a.py", 'def f():\n    return "text"\n', []),
        ("a.py", 'def f():\n    x = 1\n    "note"\n    return x\n', [3]),
        ("a.yaml", "key: value # note\n", [1]),
        ("a.yaml", "key: Don't # note\n", [1]),
        ("a.yaml", "t: >\n  {{ a }}\n  {# note #}\n  {{ b }}\n", [3]),
        ("a.yaml", "t: >\n  {# one\n  two #}\n", [2]),
        ("a.yaml", "# heading\nkey: value\n", [1]),
        ("a.yml", 'msg: "a # b"\nurl: x#y\n', []),
        ("a.yml", f"- uses: actions/checkout@{SHA} # v4.1.0\n", []),
        ("a.yml", f"image: ghcr.io/x/y@{DIGEST} # v2\n", []),
        ("a.yml", "- uses: actions/checkout@v4 # v4.1.0\n", [1]),
        ("a.toml", "# setting\nx = 1\n", [1]),
        ("a.sh", "#!/bin/sh\necho hi\n", []),
        (".gitignore", "# build\ndist/\n", [1]),
        ("a.css", "a { color: red; }\n/* note */\n", [2]),
        ("a.html", "<p>x</p>\n<!-- note -->\n", [2]),
        ("a.ts", "const s = css`\n  a { b: c; }\n  /* note */\n`;\n", [3]),
        ("a.ts", "const t = html`\n  <p>x</p>\n  <!-- note -->\n`;\n", [3]),
        ("a.ts", 'const url = "http://x/*y*/";\n', []),
    ],
)
def test_comments_are_found_on_their_lines(name, text, lines):
    assert [line for line, _ in checker(Path(name))(text)] == lines


@pytest.mark.parametrize("name", ["a.png", "a.json", "a.md", "LICENSE"])
def test_other_files_are_not_checked(name):
    assert checker(Path(name)) is None


@pytest.fixture(autouse=True)
def no_outer_git(monkeypatch):
    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)


def repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    return tmp_path


def test_a_clean_repository_passes(tmp_path, capsys):
    root = repo(tmp_path, {"a.py": "x = 1\n", "b.yaml": "k: v\n", "c.png": "\x89"})

    assert main(["check", str(root)]) == 0
    assert capsys.readouterr().out == ""


def test_any_comment_fails_and_is_listed(tmp_path, capsys):
    root = repo(tmp_path, {"a.py": "x = 1  # why\n", "b.yaml": "k: v\n"})

    assert main(["check", str(root)]) == 1
    assert capsys.readouterr().out.splitlines()[0] == "a.py:1: # why"


def test_untracked_files_are_not_checked(tmp_path):
    root = repo(tmp_path, {"a.py": "x = 1\n"})
    (root / "new.py").write_text("x = 1  # why\n")

    assert main(["check", str(root)]) == 0
