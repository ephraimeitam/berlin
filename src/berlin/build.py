"""Entry point: turn posts/ into a static site in _site/."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from berlin.content import PHOTO_SUFFIXES, PostError, read_posts
from berlin.images import Photo, process_photo
from berlin.render import feed_xml, post_url, render_page, site_pages, sitemap_xml
from berlin.site import SITE, Site

DEFAULT_OUTPUT = Path("_site")
DEFAULT_SOURCE = Path()


def build(output: Path = DEFAULT_OUTPUT, source: Path = DEFAULT_SOURCE, site: Site = SITE) -> Path:
    """Write the site into ``output`` and return the path of its home page.

    ``source`` is the folder holding ``posts/``, ``templates/`` and ``static/``.
    ``output`` is emptied first, so pages of removed posts do not linger. Resized
    photos are cached in ``source/.cache/photos`` and reused while unchanged.
    A post may use only the tags in ``site.tags``. The first image in ``source/about/``,
    if any, is the author's photo on the about page.
    """
    resolved_source = source.resolve()
    resolved_output = output.resolve()
    if resolved_output == resolved_source or resolved_output in resolved_source.parents:
        raise ValueError(f"refusing to empty {output}: it holds the source folder")

    template = (source / "templates" / "page.html").read_text(encoding="utf-8")
    posts_root = source / "posts"
    posts = read_posts(posts_root, site.tags, site.lines, site.kinds) if posts_root.is_dir() else []

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    shutil.copytree(source / "static", output / "static")

    cache = source / ".cache" / "photos"
    photos: dict[tuple[str, str], tuple[Photo, ...]] = {}
    for post in posts:
        folder = output / post_url(post)
        photos[(post.trip, post.slug)] = tuple(
            process_photo(path, folder, f"{number:02}", cache)
            for number, path in enumerate(post.photos, start=1)
        )

    about_photo = None
    about = sorted(
        path
        for path in (source / "about").glob("*")
        if path.is_file() and path.suffix.lower() in PHOTO_SUFFIXES
    )
    if about:
        about_photo = process_photo(about[0], output / "about", "author", cache)

    pages = site_pages(site, posts, photos, about_photo)
    for page in pages:
        target = output / page.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_page(template, page, site), encoding="utf-8")
    (output / "feed.xml").write_text(feed_xml(site, posts), encoding="utf-8")
    (output / "sitemap.xml").write_text(sitemap_xml(site, pages), encoding="utf-8")
    return output / "index.html"


def index_search(site: Path) -> int:
    """Run Pagefind over the built ``site``; return how many pages it indexed.

    Pagefind writes its index and search UI into ``site/pagefind/``. Only the posts
    are indexed: they mark their title and text with ``data-pagefind-body``.
    """
    result = subprocess.run(
        [sys.executable, "-m", "pagefind", "--site", str(site)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"Search index failed:\n{result.stdout}{result.stderr}")
    entry = json.loads((site / "pagefind" / "pagefind-entry.json").read_text(encoding="utf-8"))
    return sum(int(language["page_count"]) for language in entry["languages"].values())


def main() -> None:
    try:
        index = build()
    except PostError as error:
        raise SystemExit(f"Build failed: {error}") from None
    pages = index_search(index.parent)
    print(f"Wrote {index.parent}/ and indexed {pages} posts for search")
