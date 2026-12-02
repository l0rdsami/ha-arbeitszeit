"""Release version from the last tag and the merged PR title (PLAN §8b)."""

import pytest

from scripts.next_version import main, next_version


@pytest.mark.parametrize(
    ("last_tag", "title", "expected"),
    [
        ("v0.1.0", "fix: correct midnight split", "v0.1.1"),
        ("v0.1.1", "feat: add calendar view", "v0.2.0"),
        ("v0.2.0", "feat!: new storage format", "v1.0.0"),
        ("v1.2.3", "fix!: drop old option", "v2.0.0"),
        ("v1.2.3", "perf: faster ledger", "v1.2.4"),
        ("v1.2.3", "feat(ledger): credit Einsatz", "v1.3.0"),
        ("v1.2.3", "fix(ledger)!: change rounding", "v2.0.0"),
        ("v1.2.3", "refactor!: rename domain", "v2.0.0"),
        ("v0.9.9", "feat: add export", "v0.10.0"),
        (None, "feat: first feature", "v0.1.0"),
    ],
)
def test_bump_follows_the_pr_title(last_tag, title, expected):
    assert next_version(last_tag, title) == expected


@pytest.mark.parametrize(
    "title",
    [
        "chore(deps): update dependency pytest",
        "ci: pin actions",
        "docs: explain setup",
        "test: more ledger cases",
        "refactor: split module",
        "build: bump python",
    ],
)
def test_housekeeping_titles_do_not_release(title):
    assert next_version("v0.1.0", title) is None


@pytest.mark.parametrize(
    "title",
    [
        "Add calendar view",
        "feat add calendar view",
        "feat:",
        "feat:no space",
        "wip: something",
        "",
    ],
)
def test_non_conventional_title_is_an_error(title):
    with pytest.raises(ValueError, match="Conventional"):
        next_version("v0.1.0", title)


def test_invalid_last_tag_is_an_error():
    with pytest.raises(ValueError, match="tag"):
        next_version("release-3", "fix: x")


def test_cli_prints_the_next_version(capsys):
    assert main(["--last-tag", "v0.1.0", "--title", "fix: x"]) == 0
    assert capsys.readouterr().out.strip() == "v0.1.1"


def test_cli_treats_an_empty_tag_as_no_tag_yet(capsys):
    assert main(["--last-tag", "", "--title", "feat: x"]) == 0
    assert capsys.readouterr().out.strip() == "v0.1.0"


def test_cli_prints_nothing_when_there_is_no_release(capsys):
    assert main(["--last-tag", "v0.1.0", "--title", "ci: x"]) == 0
    assert capsys.readouterr().out == ""


def test_cli_fails_on_a_bad_title(capsys):
    assert main(["--last-tag", "v0.1.0", "--title", "oops"]) == 1
    assert "Conventional" in capsys.readouterr().err
