"""Next release version from the last tag and the merged PR title.

Usage: next_version.py --last-tag v0.1.0 --title "feat: something"
Prints the new tag (e.g. v0.2.0); prints nothing if the title does not release;
exits 1 if the title is not a Conventional Commit.
"""

from __future__ import annotations

import argparse
import re
import sys

_TITLE = re.compile(
    r"^(?P<type>feat|fix|perf|refactor|test|docs|ci|build|chore)"
    r"(\([^)\s]+\))?(?P<breaking>!)?: \S"
)
_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def next_version(last_tag: str | None, title: str) -> str | None:
    """New tag for `title`, or None if it does not release. Raises ValueError."""
    match = _TITLE.match(title)
    if not match:
        msg = f"Title is not a Conventional Commit: {title!r}"
        raise ValueError(msg)
    if last_tag:
        tag = _TAG.match(last_tag)
        if not tag:
            msg = f"Not a version tag: {last_tag!r}"
            raise ValueError(msg)
        major, minor, patch = (int(g) for g in tag.groups())
    else:
        major = minor = patch = 0
    kind = match["type"]
    if match["breaking"]:
        return f"v{major + 1}.0.0"
    if kind == "feat":
        return f"v{major}.{minor + 1}.0"
    if kind in ("fix", "perf"):
        return f"v{major}.{minor}.{patch + 1}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--last-tag", default="")
    parser.add_argument("--title", required=True)
    args = parser.parse_args(argv)
    try:
        version = next_version(args.last_tag or None, args.title)
    except ValueError as err:
        print(err, file=sys.stderr)
        return 1
    if version:
        print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
