---
name: plan-to-issues
description: Turn one milestone of docs/PLAN.md into GitHub issues with acceptance criteria, labels and the milestone set. Use when starting a milestone (M0, M1, ...) or when asked to create its backlog.
---

# Plan to issues

Argument: the milestone, e.g. `M1`.

## Steps

1. Read the milestone's table in `docs/PLAN.md` §7. Each row is one issue.
2. For each row, read the sections of `docs/PLAN.md` it touches (decisions, architecture, post format, privacy). Acceptance criteria come from there, not from imagination. If the plan leaves something undecided, list it as a question rather than inventing an answer.
3. List existing issues so nothing is created twice:
   `gh issue list --state all --limit 200 --json number,title,milestone`
4. Find the milestone's exact title: `gh api repos/{owner}/{repo}/milestones --jq '.[].title'`. If it does not exist, include creating it in the list for step 5.
5. Show the user the issues you are about to create (title, labels, criteria) and wait for a yes. Issues are tedious to undo.
6. Create them in roadmap order with `gh issue create`, so issue numbers follow the plan.
7. Add the GitHub issue numbers to the milestone's table in `docs/PLAN.md` on the current branch.

## Each issue

- **Title:** imperative and specific, in English. "Build post, trip and home pages with a base path", not "Build stuff".
- **Body:** the sections of `.github/ISSUE_TEMPLATE/task.md`: Goal, Acceptance criteria (each one checkable, including the tests it needs), References (`docs/PLAN.md §n`), Depends on.
- **Labels:** one type (`feat`, `bug`, `chore`, `docs`, `content`), one area (`build`, `design`, `content`, `infra`, `docs`).
- **Milestone:** the one being planned.

## Rules

- English only. Hebrew appears only when quoting text that will be on the site.
- No names of other people from the Facebook group.
- An issue should fit one pull request. Split a row that is clearly larger, and say that you did.
- Do not create issues for milestones other than the one asked for.

## Report

The created issues as a list of number, title and link, and anything ambiguous in the plan and how you resolved it.
