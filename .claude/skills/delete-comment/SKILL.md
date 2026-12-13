---
name: delete-comment
description: Remove code comments from this repository. Sorts every comment into tautology, stale, excuse or decision record, deletes it, proposes an issue for any hack it excused, and moves decisions that no test pins into docs/adr. Use when the user runs /delete-comment, asks to clean up comments, or when scripts/check_comments.py or the ESLint no-comments rule fails.
---

# /delete-comment

This repository allows no comments (docs/adr/0006-no-code-comments.md). `scripts/check_comments.py` checks every tracked file. `frontend/eslint/no-comments.js` checks TypeScript and JavaScript, with `noInlineConfig` on. Any finding fails the check; there is no baseline.

An optional argument limits the run to a path, for example `/delete-comment custom_components/arbeitszeit/core`.

## 1. List the comments

```bash
.venv/bin/python scripts/check_comments.py
(cd frontend && npx eslint .)
```

Comments on lines next to each other usually form one unit.

## 2. Sort each comment

Read the code around each comment, at least the enclosing function, then pick one category:

| Category | Test | Action |
| --- | --- | --- |
| **Tautology** | It repeats the code: names, types, section markers, a docstring that restates the signature or the test name. | Delete it. |
| **Stale** | Commented-out code, or text that no longer matches the code, such as a reference to a removed feature or PR. | Delete it. If it hid a bug, treat it as an excuse. |
| **Excuse** | It justifies a workaround: `TODO`, "for now", "cannot happen", and **every suppression** (`noqa`, `type: ignore`, `pragma: no cover`, `eslint-disable`, `@ts-ignore`, `@ts-expect-error`). | Fix the code if that is small. Otherwise delete the comment and propose an issue (step 3). |
| **Decision record** | It records a non-obvious decision that a reader would otherwise undo. | If a test already pins the decision, delete the comment. Otherwise move it into an ADR (step 4). |

Usage instructions (how to run something, what a setting means) go into the README.

Show the sorting as a table (file:line, category, reason) before you delete anything.

## 3. Excuses

Write one proposed issue per hack: the files and lines, the deleted text, and a concrete fix. Do not file it yourself unless the user says so. List it in the PR body instead.

## 4. ADRs

Only for decisions we really need. Write them as `docs/adr/NNNN-slug.md`, numbered after the highest one, and list them in `docs/adr/README.md`. Group by decision, not by file. Check every claim against the code. Extend an existing ADR when one fits. Use this format: title, Status, Date, Context, Decision, Consequences. No personal data, because the repository is public.

## 5. Delete

Remove a whole-line comment together with its line. Remove a trailing comment together with the space before it. Then run `ruff format` and `prettier` on the touched files.

## 6. Verify and report

Run the two checks from step 1, then the suite: `.venv/bin/pytest`, `.venv/bin/ruff check .`, and `npm run lint && npm test && npm run build` in `frontend/`. The rebuilt bundle must match the committed one.

Report the counts per category, the ADRs you added and the proposed issues.
