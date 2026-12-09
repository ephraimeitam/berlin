"""Entry point: turn posts/ into a static site in _site/.

For now this writes the home page and the static files; trip and post pages
arrive in #9 (docs/PLAN.md §7).
"""

import shutil
from pathlib import Path

from berlin.render import Page, home_content, render_page
from berlin.site import SITE

DEFAULT_OUTPUT = Path("_site")
DEFAULT_SOURCE = Path()


def build(output: Path = DEFAULT_OUTPUT, source: Path = DEFAULT_SOURCE) -> Path:
    """Write the site into ``output`` and return the path of its home page.

    ``source`` is the folder holding ``templates/`` and ``static/``.
    """
    template = (source / "templates" / "page.html").read_text(encoding="utf-8")
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source / "static", output / "static", dirs_exist_ok=True)

    index = output / "index.html"
    home = Page(content=home_content(SITE), depth=0)
    index.write_text(render_page(template, home, SITE), encoding="utf-8")
    return index


def main() -> None:
    index = build()
    print(f"Wrote {index}")
