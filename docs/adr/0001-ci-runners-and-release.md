# 0001. CI runners, secret scan and release

- Status: Accepted
- Date: 2026-12-13 (recorded from inline comments)

## Context
This repository accepts public pull requests. Standard GitHub-hosted runners are free for public repositories.

## Decision
- All workflows explicitly use `ubuntu-latest`. Four Python jobs split tracked test files by sorted index. The required `tests` job combines branch coverage before applying both thresholds.
- TruffleHog is installed as a binary instead of its Docker action. Its version is kept in `TRUFFLEHOG_VERSION` and updated by a Renovate custom manager.
- The secret scan covers the diff on a pull request, the pushed commits on a push to `main`, and the full history in the weekly run.
- The release workflow reads the PR number from the merge commit subject (`Merge pull request #N …`), since every merge is a merge commit. Only if that fails does it ask the API, with retries, because the API can return nothing while GitHub is degraded.
- `check-yaml` runs with `--unsafe` because blueprints use Home Assistant's `!input` tag. The syntax is still checked.
- ruff allows the en dash as a confusable, because the session labels use it (`Mo 01.12. 08:12–12:30`).

## Consequences
A squash-merge setting would push every release onto the slower API path.
