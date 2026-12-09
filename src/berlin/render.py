"""Fill the page template. Pure functions: strings in, strings out."""

import re
from dataclasses import dataclass
from html import escape
from string import Template

from berlin.site import Site

# Runs of Latin letters and digits inside Hebrew text, such as "Ich bin ein Berliner".
LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z0-9 ,.'’-]*[A-Za-z0-9]|[A-Za-z]")


@dataclass(frozen=True)
class Page:
    """One page of the site.

    ``content`` is HTML. ``depth`` is how many folders below the site root the page
    lives (home 0, a trip 1, a post 2); every link to the site's own files is made
    relative from it, so the site works under /berlin/ and on localhost alike.
    """

    content: str
    depth: int
    title: str | None = None


def root(depth: int) -> str:
    """The relative path from a page at ``depth`` back to the site root."""
    return "../" * depth if depth else "./"


def isolate_latin(text: str) -> str:
    """Escape ``text`` and wrap Latin runs in <bdi> so they do not flip punctuation."""
    parts: list[str] = []
    end = 0
    for match in LATIN_RUN.finditer(text):
        parts.append(escape(text[end : match.start()]))
        parts.append(f'<bdi dir="ltr">{escape(match.group(0))}</bdi>')
        end = match.end()
    parts.append(escape(text[end:]))
    return "".join(parts)


def render_page(template: str, page: Page, site: Site) -> str:
    title = f"{page.title} · {site.name}" if page.title else site.name
    return Template(template).substitute(
        title=escape(title),
        root=root(page.depth),
        site_name=escape(site.name),
        tagline=isolate_latin(site.tagline),
        author=escape(site.author),
        content=page.content,
    )


def home_content(site: Site) -> str:
    """The home page body. Trips and posts are added in #9."""
    paragraphs = "\n".join(f"<p>{escape(p)}</p>" for p in site.intro)
    return f'<section class="intro">\n{paragraphs}\n</section>'
