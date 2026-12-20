"""End to end: a small fake posts/ folder built into a temporary directory."""

import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

from berlin.build import build, index_search
from berlin.content import PostError
from berlin.site import SITE as REAL_SITE
from berlin.site import Site

ROOT = Path(__file__).resolve().parent.parent

# The guide fields every post must have (#40).
GUIDE = "line: walks\nkind: מקום\nlead: פתיח.\nchecked: 2024-07\n"

POSTS = {
    "2023-05-14-tempelhof": (
        "title: טמפלהוף\ndate: 2023-05-14\ntrip: 2023\n"
        f"{GUIDE}tags: פארקים, אמנות\n"
        "places: Tempelhofer Feld | 52.4730, 13.4039\n---\n"
        "הלכנו ל-Tempelhofer Feld. אתר: https://www.thf-berlin.de/\n\n"
        "מחיר: 3 < 5 & זול.\n"
    ),
    "2024-07-28-haus-der-liebe": (
        f"title: בית האהבה\ndate: 2024-07-28\ntrip: 2024\n{GUIDE}tags: אמנות\n---\nתערוכה.\n"
    ),
    "2024-07-30-boros": (
        f"title: <b>בורוס</b>\ndate: 2024-07-30\ntrip: 2024\n{GUIDE}---\nבונקר.\n"
    ),
}

SITE = Site(
    name="אתר",
    tagline="",
    author="אפרים",
    intro=(),
    url="https://example.org/berlin/",
    tags={"פארקים": "parks", "אמנות": "art"},
    lines=REAL_SITE.lines,
    kinds=REAL_SITE.kinds,
)


# Addresses the header and footer link to before the pages exist: the line pages and
# "start" arrive in #43, the search page in #44, the about page in #45. Remove each
# entry as its page lands.
PENDING = {"start", "jewish", "nature", "art", "walks", "search", "about"}


class BuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.source = base / "source"
        shutil.copytree(ROOT / "templates", self.source / "templates")
        shutil.copytree(ROOT / "static", self.source / "static")
        for folder, text in POSTS.items():
            (self.source / "posts" / folder).mkdir(parents=True)
            (self.source / "posts" / folder / "post.txt").write_text(text, encoding="utf-8")
        Image.new("RGB", (2400, 1800), "green").save(
            self.source / "posts" / "2023-05-14-tempelhof" / "01.jpg"
        )
        self.output = base / "nested" / "_site"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def pages(self) -> dict[str, str]:
        return {
            p.relative_to(self.output).as_posix(): p.read_text(encoding="utf-8")
            for p in self.output.rglob("*.html")
        }

    def test_writes_home_trip_and_post_pages(self) -> None:
        index = build(self.output, self.source, SITE)

        self.assertEqual(index, self.output / "index.html")
        self.assertEqual(
            sorted(self.pages()),
            [
                "2023/index.html",
                "2023/tempelhof/index.html",
                "2024/boros/index.html",
                "2024/haus-der-liebe/index.html",
                "2024/index.html",
                "index.html",
                "map/index.html",
                "tags/art/index.html",
                "tags/index.html",
                "tags/parks/index.html",
            ],
        )

    def test_every_page_is_hebrew_rtl_with_relative_links(self) -> None:
        build(self.output, self.source, SITE)

        for path, html in self.pages().items():
            with self.subTest(page=path):
                self.assertIn('<html lang="he" dir="rtl">', html)
                self.assertIsNone(re.search(r'(href|src)="/', html))

    def test_every_internal_link_resolves(self) -> None:
        build(self.output, self.source, SITE)
        index_search(self.output)

        for path, html in self.pages().items():
            page = self.output / path
            for href in re.findall(r'(?:href|src)="([^"]+)"', html):
                if href.startswith(("http:", "https:", "mailto:")):
                    continue
                target = (page.parent / href.split("?")[0].split("#")[0]).resolve()
                if target.relative_to(self.output.resolve()).as_posix().rstrip("/") in PENDING:
                    continue
                if target.is_dir():
                    target = target / "index.html"
                with self.subTest(page=path, href=href):
                    self.assertTrue(target.is_file())

    def test_no_page_loads_anything_from_another_host(self) -> None:
        build(self.output, self.source, SITE)
        # What a browser fetches by itself: src, srcset, stylesheet and icon links, CSS
        # url() and @import. Links the reader follows, canonical and alternate links,
        # and the map's tiles (the one exception, decision 14, loaded by map.js) are
        # not in this list.
        fetched = re.compile(
            r'(?:\bsrc|\bsrcset)="([^"]*)"|<link\b[^>]*\brel="(?:stylesheet|icon|preload)"[^>]*\bhref="([^"]*)"'
            r"|url\(\s*[\"']?([^)\"']*)|@import\s+[\"']([^\"']*)"
        )
        sources = {path: html for path, html in self.pages().items()}
        for css in (self.output / "static").rglob("*.css"):
            sources[css.relative_to(self.output).as_posix()] = css.read_text(encoding="utf-8")

        for path, text in sources.items():
            for match in fetched.finditer(text):
                for address in filter(None, match.groups()):
                    with self.subTest(page=path, address=address):
                        self.assertNotRegex(address.strip(), r"^(?:[a-z][a-z0-9+.-]*:)?//")

    def test_pages_have_the_header_and_footer_links(self) -> None:
        build(self.output, self.source, SITE)
        pages = self.pages()

        home = pages["index.html"]
        post = pages["2023/tempelhof/index.html"]
        self.assertIn('<a href="./start/">מתחילים כאן</a>', home)
        self.assertIn('<a href="../../jewish/">ברלין היהודית</a>', post)
        self.assertIn('<a href="../../feed.xml">RSS</a>', post)

    def test_text_is_escaped_and_urls_are_links(self) -> None:
        build(self.output, self.source, SITE)
        pages = self.pages()

        tempelhof = pages["2023/tempelhof/index.html"]
        self.assertIn("3 &lt; 5 &amp; זול", tempelhof)
        self.assertIn('<a href="https://www.thf-berlin.de/" dir="ltr" rel="noopener">', tempelhof)
        self.assertIn("&lt;b&gt;בורוס&lt;/b&gt;", pages["2024/boros/index.html"])

    def test_writes_resized_photos_beside_the_post(self) -> None:
        build(self.output, self.source, SITE)
        folder = self.output / "2023" / "tempelhof"

        self.assertEqual(
            sorted(p.name for p in folder.iterdir()), ["01-1600.jpg", "01-800.jpg", "index.html"]
        )
        html = (folder / "index.html").read_text(encoding="utf-8")
        self.assertIn('srcset="01-800.jpg 800w, 01-1600.jpg 1600w"', html)
        self.assertFalse((folder / "01.jpg").exists(), "originals are not published")

    def test_copies_the_static_files(self) -> None:
        build(self.output, self.source, SITE)

        self.assertTrue((self.output / "static" / "style.css").is_file())
        self.assertTrue((self.output / "static" / "favicon.svg").is_file())

    def test_removes_pages_of_deleted_posts(self) -> None:
        build(self.output, self.source, SITE)
        shutil.rmtree(self.source / "posts" / "2024-07-30-boros")

        build(self.output, self.source, SITE)

        self.assertFalse((self.output / "2024" / "boros").exists())

    def test_builds_a_home_page_without_posts(self) -> None:
        shutil.rmtree(self.source / "posts")

        build(self.output, self.source, SITE)

        self.assertEqual(sorted(self.pages()), ["index.html"])

    def test_a_broken_post_stops_the_build(self) -> None:
        (self.source / "posts" / "2024-07-30-boros" / "post.txt").write_text(
            "title: x\n---\ny\n", encoding="utf-8"
        )

        with self.assertRaises(PostError):
            build(self.output, self.source, SITE)

    def test_tag_pages_list_their_posts_across_trips_newest_first(self) -> None:
        build(self.output, self.source, SITE)
        pages = self.pages()

        art = pages["tags/art/index.html"]
        self.assertLess(
            art.index('href="../../2024/haus-der-liebe/"'),
            art.index('href="../../2023/tempelhof/"'),
        )
        self.assertNotIn("boros", art)
        self.assertIn('href="../../tags/parks/"', pages["2023/tempelhof/index.html"])
        self.assertIn('href="tags/"', pages["index.html"])

    def test_every_map_pin_links_to_a_post_and_leaflet_is_published(self) -> None:
        build(self.output, self.source, SITE)
        page = self.output / "map" / "index.html"
        html = page.read_text(encoding="utf-8")

        match = re.search(r'id="places">(.*?)</script>', html)
        assert match is not None
        places = json.loads(match.group(1))
        self.assertEqual([p["name"] for p in places], ["Tempelhofer Feld"])
        for place in places:
            self.assertTrue((page.parent / place["href"] / "index.html").is_file())
        self.assertIn('<link rel="stylesheet" href="../static/leaflet/leaflet.css">', html)
        for name in ("leaflet/leaflet.js", "leaflet/leaflet.css", "leaflet/LICENSE", "map.js"):
            self.assertTrue((self.output / "static" / name).is_file(), name)

    def test_search_indexes_the_posts_only(self) -> None:
        build(self.output, self.source, SITE)

        self.assertEqual(index_search(self.output), 3)
        for name in ("pagefind-ui.js", "pagefind-ui.css", "pagefind.js"):
            self.assertTrue((self.output / "pagefind" / name).is_file(), name)

    def test_writes_the_feed_and_a_sitemap_of_every_page(self) -> None:
        build(self.output, self.source, SITE)

        feed = ET.parse(self.output / "feed.xml").getroot()
        self.assertEqual(len(feed.findall("channel/item")), len(POSTS))
        sitemap = ET.parse(self.output / "sitemap.xml").getroot()
        urls = {
            loc.text for loc in sitemap.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
        }
        pages = {
            "https://example.org/berlin/" + path.removesuffix("index.html") for path in self.pages()
        }
        self.assertEqual(urls, pages)

    def test_an_unknown_tag_stops_the_build(self) -> None:
        (self.source / "posts" / "2024-07-30-boros" / "post.txt").write_text(
            f"title: בורוס\ndate: 2024-07-30\ntrip: 2024\n{GUIDE}tags: בונקרים\n---\nבונקר.\n",
            encoding="utf-8",
        )

        with self.assertRaises(PostError) as caught:
            build(self.output, self.source, SITE)
        self.assertIn("unknown tag 'בונקרים'", caught.exception.message)
        self.assertEqual(caught.exception.line, 8)

    def test_an_unknown_line_or_kind_stops_the_build(self) -> None:
        path = self.source / "posts" / "2024-07-30-boros" / "post.txt"
        for header, message in (
            (GUIDE.replace("walks", "food"), "unknown line 'food'"),
            (GUIDE.replace("מקום", "מסעדה"), "unknown kind 'מסעדה'"),
        ):
            with self.subTest(message=message):
                path.write_text(
                    f"title: בורוס\ndate: 2024-07-30\ntrip: 2024\n{header}---\nבונקר.\n",
                    encoding="utf-8",
                )
                with self.assertRaises(PostError) as caught:
                    build(self.output, self.source, SITE)
                self.assertIn(message, caught.exception.message)
                self.assertEqual(caught.exception.path, path)

    def test_refuses_to_empty_the_source_folder(self) -> None:
        with self.assertRaises(ValueError):
            build(self.source, self.source, SITE)
        self.assertTrue((self.source / "posts").is_dir())


if __name__ == "__main__":
    unittest.main()
