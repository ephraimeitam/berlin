---
name: verify
description: Run every quality gate that CI runs (lint, format, typecheck, tests, build) and report what failed. Use before opening or updating a pull request, or when asked whether the branch is ready.
---

# Verify

Run the same gates as `.github/workflows/ci.yml`, cheapest first, and report the result of each.

## Steps

Run these in order from the repository root. Keep going after a failure so the report is complete, except where noted.

1. `uv sync --locked` (if this fails, `uv.lock` is out of date: stop and report it)
2. `uv run ruff check`
3. `uv run ruff format --check`
4. `uv run mypy`
5. `uv run python -m unittest`
6. `uv run build`

If step 4 fails because a module cannot be imported, step 6 will fail for the same reason: report it once.

## Fixing

- Formatting: run `uv run ruff format` and re-check. This is the only failure to fix without asking.
- Anything else: show the failing output and the cause. Fix it only if the user asked for a fix, or if the failure is in code changed on this branch.
- Never make a gate pass by weakening it: no removing ruff rules, no `# noqa` or `# type: ignore` to silence a real finding, no relaxing `strict` in mypy, no skipping a test. If a gate looks wrong, say so and stop.

## Report

One line per gate with pass or fail, then the details of each failure: the command, the relevant output, and the file and line. State the test count. If everything passed, say so plainly and mention anything the gates do not cover for this change, such as pages that were not looked at in a browser (use `/rtl-check` once it exists).
