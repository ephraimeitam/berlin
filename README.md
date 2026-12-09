# Berlin

My yearly trips to Berlin since 2018, as a static site. The posts were first written in a Facebook travellers' group.

The site: https://ephraimeitam.github.io/berlin/ (built and published by `.github/workflows/deploy.yml` on every merge to `main`).

The plan, decisions and roadmap are in [docs/PLAN.md](docs/PLAN.md).

## Setup

Needs [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the dependencies.

```bash
uv sync
git config core.hooksPath .githooks
```

## Build and preview

```bash
uv run build    # writes the site to _site/ and its search index
uv run serve    # serves _site/ on http://localhost:8000
```

## Checks

```bash
uv run ruff check
uv run ruff format --check
uv run mypy
uv run python -m unittest
```
