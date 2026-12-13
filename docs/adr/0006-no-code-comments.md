# 0006. No code comments

- Status: Accepted
- Date: 2026-12-13

## Context
Most comments repeated the code or had gone stale. The useful ones recorded decisions that are easy to miss inline.

## Decision
- No comments and no docstrings, in any language: Python, TypeScript/JavaScript, YAML (blueprints, workflows, `services.yaml`), TOML, shell, CSS and HTML (including `css` templates in TypeScript).
- Allowed: shebangs, and the `# <ref>` note after an action or image pinned to a commit SHA or digest.
- Suppressions count as comments (`# noqa`, `# type: ignore`, `# pragma: no cover`, `eslint-disable`, `@ts-ignore`, `@ts-expect-error`). Fix the code instead. ESLint runs with `noInlineConfig`.
- A decision worth keeping goes into `docs/adr`, but only when a test does not already pin it. A hack goes into an issue. Usage instructions go into the README.
- `scripts/check_comments.py` checks every tracked file (`tokenize` for comments, `ast` for docstrings, patterns for the rest). `frontend/eslint/no-comments.js` covers TypeScript and JavaScript. The checker runs in the CI `lint` job, ESLint in the `frontend` job (`npm run lint`), both in the pre-push hook. There is no baseline: any finding fails.
- The `/delete-comment` skill (`.claude/skills/delete-comment`) repeats the clean-up.

## Consequences
Explanations live in names, tests, ADRs and issues. Generated files (the committed bundle, the lockfile) are skipped by the checker.
