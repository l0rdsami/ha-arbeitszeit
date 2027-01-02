#!/usr/bin/env python3
import ast
import io
import re
import subprocess
import sys
import tokenize
from collections.abc import Iterator
from pathlib import Path

HASH = {".yaml", ".yml", ".toml", ".sh", ".txt"}
HASH_NAMES = {".gitignore"}
BLOCK = {".css", ".html"}
SKIP = {
    "frontend/package-lock.json",
    "custom_components/arbeitszeit/frontend/arbeitszeit.js",
}
PINNED = re.compile(r"@(?:[0-9a-f]{40}|sha256:[0-9a-f]{64})\s+#\s*\S+\s*$")
TEMPLATE_IN_TS = re.compile(r"(?:css|html)`(.*?)`", re.S)
JINJA = re.compile(r"\{#.*?#\}", re.S)

HELP = """{found} comment(s), docstring(s) or suppression(s). None are allowed.
- Repeats the code, or is outdated: delete it.
- Excuses a workaround, or suppresses a check: fix the code, or propose an issue.
- A decision: pin it with a test. Only if no test can, add it to docs/adr
  (no personal data, this repository is public).
- How to use something: README."""

Finding = tuple[int, str]


def python(text: str) -> Iterator[Finding]:
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT and not (
            tok.start == (1, 0) and tok.string.startswith("#!")
        ):
            yield tok.start[0], tok.string
    for node in ast.walk(ast.parse(text)):
        if (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            yield node.lineno, "string statement"


def _hash_start(line: str) -> int | None:
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"" and (i == 0 or not line[i - 1].isalnum()):
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1].isspace()):
            return i
    return None


def hashes(text: str) -> Iterator[Finding]:
    for match in JINJA.finditer(text):
        yield text.count("\n", 0, match.start()) + 1, match.group(0)[:60]
    masked = JINJA.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    for number, line in enumerate(masked.splitlines(), 1):
        start = _hash_start(line)
        if start is None or (number == 1 and line.startswith("#!")):
            continue
        if PINNED.search(line):
            continue
        yield number, line[start:].strip()


def blocks(text: str, offset: int = 0) -> Iterator[Finding]:
    for match in re.finditer(r"/\*.*?\*/|<!--.*?-->", text, re.S):
        yield text.count("\n", 0, match.start()) + 1 + offset, match.group(0)[:60]


def typescript(text: str) -> Iterator[Finding]:
    for match in TEMPLATE_IN_TS.finditer(text):
        yield from blocks(match.group(1), text.count("\n", 0, match.start(1)))


def checker(path: Path):
    if path.suffix in HASH or path.name in HASH_NAMES:
        return hashes
    if path.suffix in BLOCK:
        return blocks
    return {".py": python, ".ts": typescript}.get(path.suffix)


def tracked(root: Path) -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    ).stdout
    return [root / name for name in out.splitlines() if name not in SKIP]


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    found = 0
    for path in tracked(root):
        check = checker(path)
        if check is None or not path.is_file():
            continue
        for line, text in check(path.read_text(encoding="utf-8")):
            print(f"{path.relative_to(root)}:{line}: {text}")
            found += 1
    if found:
        print(HELP.format(found=found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
