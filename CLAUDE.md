# Berlin travel site

A static site of my Berlin travel posts, originally written in a Facebook group. Python build script → static HTML → GitHub Pages. The plan, decisions and roadmap are in `docs/PLAN.md`; read it before starting an issue.

## Language

- **The site is Hebrew.** Page text, post content and anything a reader sees are Hebrew, right-to-left.
- **Development is English.** Code, comments, commit messages, PR titles and bodies, issues, docs and skills.

## Rules

**Content**

- Posts live in `posts/<yyyy-mm-dd>-<slug>/post.txt` with their photos beside them. The format is in `docs/PLAN.md` §5.
- My own posts only. Never add other group members' names, comments or posts.
- The Facebook export never enters the repository.

**Right-to-left**

- `<html lang="he" dir="rtl">` on every page.
- CSS uses logical properties only: `margin-inline-start`, `padding-inline-end`, `inset-inline-start`, `text-align: start`. No `left` / `right`.
- Wrap dates in digits, URLs, German place names inside Hebrew sentences and other left-to-right runs in `<bdi>` or an element with `dir="ltr"` when they render wrongly.

**Links**

- The site is served at `https://berlin.ephraimeitam.com/`. Links stay relative all the same, so it works at any base path; never write a root-absolute link (`href="/..."`).

## Workflow

- Work from the roadmap in `docs/PLAN.md` §7. Use `/plan-to-issues M<n>` to create a milestone's issues.
- One issue per change, one branch per issue: `feature/<desc>`, `fix/issue-<n>`, `chore/<desc>`, `docs/<desc>`.
- Commits: `[TYPE] Short description`, with `Fixes #<n>` in the body.
- `main` is not protected on GitHub (private repo on the Free plan). The pre-push hook in `.githooks/` blocks direct pushes; enable it once per clone with `git config core.hooksPath .githooks`. Do not bypass it.
- Run `/verify` before opening or updating a PR: it runs the same gates as CI (`.github/workflows/ci.yml`).
- Do not merge a PR before its checks are green and I have approved it.
- When a decision changes, update `docs/PLAN.md` in the same PR.
