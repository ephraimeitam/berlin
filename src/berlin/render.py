"""Turn posts into pages. Pure functions: data in, HTML strings out."""

import datetime
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from email.utils import format_datetime
from html import escape
from string import Template
from xml.sax.saxutils import escape as xml_escape

from berlin.content import HEADING_MARK, INTERNAL_TARGET, LABELLED_LINK, Post, is_heading
from berlin.images import Photo, Size
from berlin.site import Site

LATEST_POSTS = 5
TAGS_TITLE = "נושאים"
MAP_TITLE = "מפה"
# Link previews show about this many characters of a description.
DESCRIPTION_LENGTH = 160
FEED_LENGTH = 300

# An article shows its cover large and two more photos beside it from 62rem up, one
# above another on a phone; the rest open under "all N photos" in a grid of columns at
# least 15rem wide (static/style.css). A photo is never shown wider than these sizes.
COVER_SIZES = "(min-width: 62rem) 50rem, 100vw"
GRID_SIZES = "(min-width: 62rem) 25rem, 100vw"
PHOTO_SIZES = "(min-width: 40rem) 25vw, 100vw"
WALK = "מסלול"
FIRST_PHOTOS = 3
RELATED = 3

PhotosByPost = Mapping[tuple[str, str], Sequence[Photo]]

HEBREW_MONTHS = (
    "ינואר",
    "פברואר",
    "מרץ",
    "אפריל",
    "מאי",
    "יוני",
    "יולי",
    "אוגוסט",
    "ספטמבר",
    "אוקטובר",
    "נובמבר",
    "דצמבר",
)

# Runs of Latin letters and digits inside Hebrew text, such as "Ich bin ein Berliner"
# or "auguststraße 14". Latin letters include accented ones (U+00C0-U+024F, without
# the multiplication and division signs).
LATIN = r"A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f"
LATIN_RUN = re.compile(f"[{LATIN}][{LATIN}0-9 ,.'’-]*[{LATIN}0-9]|[{LATIN}]")

# A range of numbers such as "2–5". Between digits a dash is neutral, so inside Hebrew
# text it can show as "5–2"; the run is isolated left to right.
NUMBER_RANGE = re.compile(r"\d+(?:\s?[–-]\s?\d+)+")

# Web addresses end at whitespace, quotes, angle brackets or Hebrew letters;
# trailing punctuation belongs to the sentence, not the address.
URL = r"https?://[^\s<>\"'֐-׿]+"
EMAIL = r"[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
LINK = re.compile(f"(?P<labelled>{LABELLED_LINK.pattern})|(?P<url>{URL})|(?P<email>{EMAIL})")
TRAILING = ".,;:!?"


@dataclass(frozen=True)
class Page:
    """One page of the site.

    ``path`` is where it is written, relative to the site root. ``content`` is HTML.
    ``depth`` is how many folders below the site root the page lives (home 0, a trip 1,
    a post 2); every link to the site's own files is made relative from it, so the site
    works under /berlin/ and on localhost alike. ``head`` is extra HTML for the page's
    <head>, such as a stylesheet only that page needs. ``description`` and ``image``
    (a photo, its file relative to the site root) are for link previews; ``kind`` is
    the Open Graph type.
    """

    path: str
    content: str
    depth: int
    title: str | None = None
    head: str = ""
    description: str = ""
    image: Size | None = None
    kind: str = "website"
    wide: bool = False


@dataclass(frozen=True)
class Trip:
    year: str
    posts: tuple[Post, ...]


def root(depth: int) -> str:
    """The relative path from a page at ``depth`` back to the site root."""
    return "../" * depth if depth else "./"


def post_url(post: Post) -> str:
    """The post's folder, relative to the site root."""
    return f"{post.trip}/{post.slug}/"


def tag_url(tag_names: Mapping[str, str], tag: str) -> str:
    """The tag's folder, relative to the site root."""
    return f"tags/{tag_names[tag]}/"


def hebrew_date(date: datetime.date) -> str:
    return f"{date.day} ב{HEBREW_MONTHS[date.month - 1]} {date.year}"


def count_posts(n: int) -> str:
    return "פוסט אחד" if n == 1 else f"{n} פוסטים"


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


def isolate_fact(text: str) -> str:
    """Like ``isolate_latin``, and number ranges such as "2–5" read left to right too."""
    parts: list[str] = []
    end = 0
    for match in NUMBER_RANGE.finditer(text):
        parts.append(isolate_latin(text[end : match.start()]))
        parts.append(f'<bdi dir="ltr">{escape(match.group(0))}</bdi>')
        end = match.end()
    parts.append(isolate_latin(text[end:]))
    return "".join(parts)


def format_text(text: str, site_root: str = "../../") -> str:
    """Escape post text, make links clickable, isolate Latin runs.

    Bare web and email addresses get ``dir="ltr"`` so they read left to right
    inside Hebrew. ``[label](target)`` links keep the label's direction; a
    ``<trip>/<slug>`` target links to that post from ``site_root``.
    """
    parts: list[str] = []
    end = 0
    for match in LINK.finditer(text):
        start = match.start()
        if match.group("labelled"):
            parts.append(isolate_latin(text[end:start]))
            parts.append(_labelled_link(match["label"], match["target"], site_root))
            end = match.end()
            continue
        address = _trim(match.group(0))
        if not address:
            continue
        parts.append(isolate_latin(text[end:start]))
        if match.group("email"):
            href = f"mailto:{address}"
            parts.append(f'<a href="{escape(href)}" dir="ltr">{escape(address)}</a>')
        else:
            parts.append(
                f'<a href="{escape(address)}" dir="ltr" rel="noopener">{escape(address)}</a>'
            )
        end = start + len(address)
    parts.append(isolate_latin(text[end:]))
    return "".join(parts)


def _labelled_link(label: str, target: str, site_root: str) -> str:
    internal = INTERNAL_TARGET.match(target)
    if internal:
        href = f"{site_root}{internal['trip']}/{internal['slug']}/"
        return f'<a href="{escape(href)}">{isolate_latin(label)}</a>'
    rel = ' rel="noopener"' if target.startswith(("http://", "https://")) else ""
    return f'<a href="{escape(target)}"{rel}>{isolate_latin(label)}</a>'


def _trim(address: str) -> str:
    while address and (
        address[-1] in TRAILING or (address[-1] == ")" and address.count("(") < address.count(")"))
    ):
        address = address[:-1]
    return address


def group_trips(posts: Sequence[Post]) -> list[Trip]:
    """Trips newest first; each trip's posts in date order."""
    by_year: dict[str, list[Post]] = {}
    for post in posts:
        by_year.setdefault(post.trip, []).append(post)
    return [
        Trip(year, tuple(sorted(by_year[year], key=lambda p: (p.date, p.slug))))
        for year in sorted(by_year, reverse=True)
    ]


def group_tags(posts: Sequence[Post]) -> dict[str, tuple[Post, ...]]:
    """Tags in name order; each tag's posts newest first."""
    by_tag: dict[str, list[Post]] = {}
    for post in posts:
        for tag in post.tags:
            by_tag.setdefault(tag, []).append(post)
    return {
        tag: tuple(sorted(by_tag[tag], key=lambda p: (p.date, p.slug), reverse=True))
        for tag in sorted(by_tag)
    }


def plain_text(text: str) -> str:
    """Post text as plain text: labelled links become their label, whitespace one space."""
    return " ".join(LABELLED_LINK.sub(lambda m: m["label"], text).split())


def summary(text: str, length: int = DESCRIPTION_LENGTH) -> str:
    """``text`` as plain text, cut at a word boundary to about ``length`` characters."""
    text = plain_text(text)
    if len(text) <= length:
        return text
    cut = text[:length].rsplit(" ", 1)[0].rstrip(".,;:!?-–")
    return f"{cut}…"


def opening(post: Post, length: int = DESCRIPTION_LENGTH) -> str:
    """The start of the post's text, across paragraphs, to about ``length`` characters."""
    return summary(" ".join(p for p in post.paragraphs if not is_heading(p)), length)


def page_url(site: Site, path: str) -> str:
    """The full address of a file of the site; a page's folder for its index.html."""
    return site.url + path.removesuffix("index.html")


def meta_tags(page: Page, site: Site) -> str:
    """Description, link preview (Open Graph) and feed tags for the page's <head>."""
    title = page.title or site.name
    url = page_url(site, page.path)
    tags = [
        f'<meta name="description" content="{escape(page.description)}">',
        f'<link rel="canonical" href="{escape(url)}">',
        f'<meta property="og:type" content="{page.kind}">',
        f'<meta property="og:site_name" content="{escape(site.name)}">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(page.description)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        '<meta property="og:locale" content="he_IL">',
    ]
    if page.image:
        tags += [
            f'<meta property="og:image" content="{escape(page_url(site, page.image.file))}">',
            f'<meta property="og:image:width" content="{page.image.width}">',
            f'<meta property="og:image:height" content="{page.image.height}">',
            '<meta name="twitter:card" content="summary_large_image">',
        ]
    tags.append(
        f'<link rel="alternate" type="application/rss+xml" title="{escape(site.name)}"'
        f' href="{root(page.depth)}feed.xml">'
    )
    return "\n".join(tags)


def feed_xml(site: Site, posts: Sequence[Post]) -> str:
    """An RSS 2.0 feed of every post, newest first: title, link, date, opening text."""
    newest = sorted(posts, key=lambda p: (p.date, p.slug), reverse=True)
    items = []
    for post in newest:
        link = xml_escape(page_url(site, post_url(post)))
        items.append(
            "<item>\n"
            f"<title>{xml_escape(post.title)}</title>\n"
            f"<link>{link}</link>\n"
            f'<guid isPermaLink="true">{link}</guid>\n'
            f"<pubDate>{_rss_date(post.date)}</pubDate>\n"
            f"<description>{xml_escape(opening(post, FEED_LENGTH))}</description>\n"
            "</item>"
        )
    updated = f"<lastBuildDate>{_rss_date(newest[0].date)}</lastBuildDate>\n" if newest else ""
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
        f"<title>{xml_escape(site.name)}</title>\n"
        f"<link>{xml_escape(site.url)}</link>\n"
        f"<description>{xml_escape(site.tagline)}</description>\n"
        "<language>he</language>\n"
        f"{updated}"
        f'<atom:link href="{xml_escape(site.url)}feed.xml" rel="self"'
        ' type="application/rss+xml"/>\n' + "\n".join(items) + "\n</channel>\n</rss>\n"
    )


def sitemap_xml(site: Site, pages: Sequence[Page]) -> str:
    """Every page's full address, for search engines."""
    urls = "\n".join(
        f"<url><loc>{xml_escape(page_url(site, page.path))}</loc></url>" for page in pages
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n"
    )


def _rss_date(date: datetime.date) -> str:
    return format_datetime(datetime.datetime.combine(date, datetime.time(), datetime.UTC))


def header_links(site: Site, site_root: str) -> str:
    """The header's links: "start", the lines in the order of ``site.lines``, the map."""
    links = [(f"{key}/", line.name) for key, line in site.lines.items()]
    links.append(("map/", "מפה"))
    return "\n".join(
        f'<a href="{site_root}{target}">{escape(label)}</a>' for target, label in links
    )


def footer_links(site: Site, site_root: str) -> str:
    """The footer's links: "start", the map, the about page and the feed."""
    start = site.lines["start"].name if "start" in site.lines else "מתחילים כאן"
    links = [
        ("start/", start),
        ("map/", "מפה"),
        ("about/", "אודות וקשר"),
        ("feed.xml", "RSS"),
    ]
    return "\n".join(
        f'<a href="{site_root}{target}">{escape(label)}</a>' for target, label in links
    )


def render_page(template: str, page: Page, site: Site) -> str:
    title = f"{page.title} · {site.name}" if page.title else site.name
    site_root = root(page.depth)
    return Template(template).substitute(
        title=escape(title),
        meta=meta_tags(page, site),
        root=site_root,
        main_class="wrap wrap-wide" if page.wide else "wrap",
        head=page.head,
        header_links=header_links(site, site_root),
        footer_links=footer_links(site, site_root),
        site_name=escape(site.name),
        tagline=isolate_latin(site.tagline),
        author=escape(site.author),
        content=page.content,
    )


def site_pages(site: Site, posts: Sequence[Post], photos: PhotosByPost | None = None) -> list[Page]:
    """Every page of the site: home, one per trip, one per post, the tag index, one
    per tag, and the map when any post has places.

    ``photos`` holds each post's resized photos, keyed by (trip, slug). Every tag a
    post uses must be in ``site.tags``.
    """
    photos = photos or {}
    trips = group_trips(posts)
    pages = [
        Page(
            "index.html",
            home_content(site, trips),
            depth=0,
            head='<link rel="stylesheet" href="pagefind/pagefind-ui.css">' if trips else "",
            description=summary(site.intro[0]) if site.intro else site.tagline,
        )
    ]
    for trip in trips:
        pages.append(
            Page(
                f"{trip.year}/index.html",
                trip_content(trip),
                depth=1,
                title=trip_title(trip.year),
                description=f"{count_posts(len(trip.posts))} מהנסיעה לברלין ב-{trip.year}",
            )
        )
        for post in trip.posts:
            post_photos = photos.get((post.trip, post.slug), ())
            cover = cover_photo(post, post_photos)
            image = None
            if cover:
                largest = cover.largest
                image = Size(f"{post_url(post)}{largest.file}", largest.width, largest.height)
            related = [
                Related(other, cover_photo(other, photos.get((other.trip, other.slug), ())))
                for other in related_posts(post, posts)
            ]
            pages.append(
                Page(
                    f"{post_url(post)}index.html",
                    post_content(post, site, post_photos, related),
                    depth=2,
                    title=post.title,
                    description=post.lead,
                    image=image,
                    kind="article",
                    wide=True,
                )
            )
    tags = group_tags(posts)
    if tags:
        pages.append(
            Page(
                "tags/index.html",
                tags_content(site, tags),
                depth=1,
                title=TAGS_TITLE,
                description=f"{len(tags)} נושאים, וכמה פוסטים יש בכל אחד",
            )
        )
        for tag, tagged in tags.items():
            pages.append(
                Page(
                    f"{tag_url(site.tags, tag)}index.html",
                    tag_content(tag, tagged),
                    depth=2,
                    title=tag,
                    description=f"{count_posts(len(tagged))} בנושא {tag}",
                )
            )
    if any(post.places for post in posts):
        pages.append(
            Page(
                "map/index.html",
                map_content(posts),
                depth=1,
                title=MAP_TITLE,
                head='<link rel="stylesheet" href="../static/leaflet/leaflet.css">',
                description="כל המקומות מהפוסטים על מפה אחת, וקישור לפוסט על כל אחד",
            )
        )
    return pages


def trip_title(year: str) -> str:
    return f"ברלין {year}"


def home_content(site: Site, trips: Sequence[Trip]) -> str:
    intro = "\n".join(f"<p>{isolate_latin(p)}</p>" for p in site.intro)
    parts = [f'<section class="intro">\n{intro}\n</section>']
    if trips:
        # Pagefind writes its index and search UI into pagefind/ after the build.
        parts.append(
            '<section class="search" aria-label="חיפוש">\n<div id="search"></div>\n'
            '<script src="pagefind/pagefind-ui.js" defer></script>\n'
            '<script src="static/search.js" defer></script>\n</section>'
        )
    if trips:
        trip_cards = "\n".join(
            _card(f"{trip.year}/", trip_title(trip.year), count_posts(len(trip.posts)))
            for trip in trips
        )
        parts.append(f'<h2>הנסיעות</h2>\n<ul class="cards">\n{trip_cards}\n</ul>')
        latest = sorted(
            (post for trip in trips for post in trip.posts),
            key=lambda p: (p.date, p.slug),
            reverse=True,
        )[:LATEST_POSTS]
        post_cards = "\n".join(_post_card(post, post_url(post)) for post in latest)
        parts.append(f'<h2>פוסטים אחרונים</h2>\n<ul class="cards">\n{post_cards}\n</ul>')
    if any(post.places for trip in trips for post in trip.posts):
        parts.append(
            f'<h2>{MAP_TITLE}</h2>\n<p><a href="map/">כל המקומות מהפוסטים על מפה אחת</a></p>'
        )
    tags = group_tags([post for trip in trips for post in trip.posts])
    if tags:
        parts.append(
            f"<h2>{TAGS_TITLE}</h2>\n{_tag_list(tags, site.tags, '')}\n"
            f'<p><a href="tags/">כל הנושאים ומספר הפוסטים בכל אחד</a></p>'
        )
    return "\n".join(parts)


def trip_content(trip: Trip) -> str:
    cards = "\n".join(_post_card(post, f"{post.slug}/") for post in trip.posts)
    return (
        f'<header class="post-header">\n<h1>{escape(trip_title(trip.year))}</h1>\n'
        f'<p class="meta">{count_posts(len(trip.posts))}</p>\n</header>\n'
        f'<ul class="cards">\n{cards}\n</ul>'
    )


def tags_content(site: Site, tags: Mapping[str, Sequence[Post]]) -> str:
    """The tag index: every tag and how many posts it has."""
    cards = "\n".join(
        _card(f"{site.tags[tag]}/", tag, count_posts(len(posts))) for tag, posts in tags.items()
    )
    return (
        f'<header class="post-header">\n<h1>{TAGS_TITLE}</h1>\n'
        f'<p class="meta">{len(tags)} נושאים</p>\n</header>\n'
        f'<ul class="cards">\n{cards}\n</ul>'
    )


def tag_content(tag: str, posts: Sequence[Post]) -> str:
    """One tag's page: its posts across trips, as given (newest first)."""
    cards = "\n".join(_post_card(post, f"../../{post_url(post)}") for post in posts)
    return (
        f'<header class="post-header">\n<h1>{isolate_latin(tag)}</h1>\n'
        f'<p class="meta">{count_posts(len(posts))} · <a href="../">כל הנושאים</a></p>\n'
        f'</header>\n<ul class="cards">\n{cards}\n</ul>'
    )


def map_places(posts: Sequence[Post]) -> list[dict[str, object]]:
    """Every place for the map script, with its post's title and address from the map
    page."""
    return [
        {
            "name": place.name,
            "lat": place.lat,
            "lon": place.lon,
            "post": post.title,
            "slug": post.slug,
            "href": f"../{post_url(post)}",
        }
        for post in posts
        for place in post.places
    ]


def map_content(posts: Sequence[Post]) -> str:
    """The map page: the map, its data, and every place as a list (newest post first),
    which is all a reader without JavaScript gets."""
    with_places = sorted(
        (post for post in posts if post.places), key=lambda p: (p.date, p.slug), reverse=True
    )
    count = sum(len(post.places) for post in with_places)
    data = json.dumps(map_places(with_places), ensure_ascii=False).replace("</", "<\\/")
    items = "\n".join(
        f'<li><a href="../{escape(post_url(post))}">{isolate_latin(post.title)}</a>\n<ul>'
        + "".join(f'<li><bdi dir="ltr">{escape(place.name)}</bdi></li>' for place in post.places)
        + "</ul></li>"
        for post in with_places
    )
    return (
        f'<header class="post-header">\n<h1>{MAP_TITLE}</h1>\n'
        f'<p class="meta">{count} מקומות מ-{count_posts(len(with_places))}</p>\n</header>\n'
        '<div id="map" class="map" dir="ltr" role="region" aria-label="מפת המקומות"></div>\n'
        f'<script type="application/json" id="places">{data}</script>\n'
        f'<h2>כל המקומות</h2>\n<ul class="places">\n{items}\n</ul>\n'
        '<script src="../static/leaflet/leaflet.js" defer></script>\n'
        '<script src="../static/map.js" defer></script>'
    )


@dataclass(frozen=True)
class Related:
    """A related article for a card: the post and its cover photo, if it has photos."""

    post: Post
    cover: Photo | None


def checked_label(checked: str) -> str:
    """``2026-07`` as "נבדק בשטח ביולי 2026" (decision 20)."""
    year, month = checked.split("-")
    return f"נבדק בשטח ב{HEBREW_MONTHS[int(month) - 1]} {year}"


def line_names(post: Post, site: Site) -> list[str]:
    """The names of the article's lines, the main one first."""
    return [site.lines[key].name for key in (post.line, *post.also)]


def related_posts(post: Post, posts: Sequence[Post], limit: int = RELATED) -> list[Post]:
    """Articles to read next, in a fixed order.

    Those with the same main line come first. Within each group, more shared lines
    (main or also), then more shared tags, then the newer post, then the slug. An
    article with no line and no tag in common is never related.
    """
    lines = {post.line, *post.also}
    tags = set(post.tags)

    def rank(other: Post) -> tuple[bool, int, int, int, str]:
        shared_lines = len(lines & {other.line, *other.also})
        shared_tags = len(tags & set(other.tags))
        return (
            other.line != post.line,
            -shared_lines,
            -shared_tags,
            -other.date.toordinal(),
            other.slug,
        )

    candidates = [
        other
        for other in posts
        if other.slug != post.slug
        and (other.line == post.line or lines & {other.line, *other.also} or tags & set(other.tags))
    ]
    return sorted(candidates, key=rank)[:limit]


def cover_photo(post: Post, photos: Sequence[Photo]) -> Photo | None:
    """The photo for cards and link previews: ``cover`` if given, else the first."""
    if not photos:
        return None
    return photos[cover_index(post)]


def _mark(line: str) -> str:
    return f'<span class="mark line-{escape(line)}" aria-hidden="true"></span>'


def post_content(
    post: Post,
    site: Site,
    photos: Sequence[Photo] = (),
    related: Sequence[Related] = (),
) -> str:
    """The article's page, as in the approved sketch (docs/PLAN.md §4, Article).

    It shows the article's lines, kind and "checked on" month, never a publication
    date (decision 20). Search indexes the title and text only (``data-pagefind-body``
    on the article, ``data-pagefind-ignore`` on everything else).
    """
    main = site.lines[post.line]
    names = " · ".join(escape(name) for name in line_names(post, site))
    marks = "".join(_mark(key) for key in (post.line, *post.also))
    walk = post.kind == WALK
    parts = [
        f'<article class="article line-{post.line}" data-pagefind-body>',
        '<header class="article-header">',
        f'<p class="crumbs" data-pagefind-ignore><a href="../../{post.line}/">'
        f"{escape(main.name)}</a> ‹ {escape(post.kind)}</p>",
        f"<h1>{isolate_latin(post.title)}</h1>",
        f'<p class="lead">{isolate_latin(post.lead)}</p>',
        '<p class="byline" data-pagefind-ignore>'
        f'<span class="marks">{marks}</span><span>{names}</span>'
        f"<span>{escape(site.author)}</span>"
        f"<span>{checked_label(post.checked)}</span></p>",
        "</header>",
    ]
    if photos:
        parts.append(photo_gallery(photos, cover_index(post)))
    parts.append('<div class="article-layout">')
    parts.append(f'<div class="post-body">\n{_body(post, walk)}\n</div>')
    facts = _facts(post)
    if facts:
        parts.append(facts)
    if post.places:
        parts.append(_places_box(post))
    parts.append("</div>")
    if post.tags:
        parts.append(_tag_list(post.tags, site.tags, "../../"))
    parts.append(_author_box(site))
    parts.append("</article>")
    if related:
        parts.append(_related_section(related, site))
    return "\n".join(parts)


def cover_index(post: Post) -> int:
    """The position of the cover among the post's photos."""
    names = [path.name for path in post.photos]
    return names.index(post.cover) if post.cover in names else 0


def _body(post: Post, walk: bool) -> str:
    """The text. In a walk each heading starts a numbered stop; elsewhere headings
    are plain."""
    if not walk:
        return "\n".join(_block(p) for p in post.paragraphs)
    intro: list[str] = []
    stops: list[list[str]] = []
    for paragraph in post.paragraphs:
        if is_heading(paragraph):
            stops.append([_block(paragraph)])
        elif stops:
            stops[-1].append(_block(paragraph))
        else:
            intro.append(_block(paragraph))
    html = "\n".join(intro)
    if stops:
        items = "\n".join(f"<li>\n{chr(10).join(stop)}\n</li>" for stop in stops)
        html += f'\n<ol class="stops">\n{items}\n</ol>'
    return html.strip()


def _facts(post: Post) -> str:
    """The "בקצרה" box: the article's facts, then its area."""
    rows = [(fact.label, fact.value) for fact in post.facts]
    if post.area:
        rows.append(("אזור", post.area))
    if not rows:
        return ""
    items = "\n".join(
        f"<dt>{isolate_latin(label)}</dt><dd>{isolate_fact(value)}</dd>" for label, value in rows
    )
    return (
        '<section class="box facts" aria-labelledby="facts-title" data-pagefind-ignore>\n'
        f'<h2 id="facts-title">בקצרה</h2>\n<dl>\n{items}\n</dl>\n</section>'
    )


def _places_box(post: Post) -> str:
    """The article's places, and a link to the map page showing only them. The map
    itself, and its tiles, are on that page, not here (decision 14)."""
    items = "".join(f'<li><bdi dir="ltr">{escape(place.name)}</bdi></li>' for place in post.places)
    return (
        '<section class="box places-box" aria-labelledby="places-title" data-pagefind-ignore>\n'
        f'<h2 id="places-title">מקומות בכתבה</h2>\n<ul>{items}</ul>\n'
        f'<a class="box-link" href="../../map/?article={escape(post.slug)}">פתחו במפה</a>\n'
        "</section>"
    )


def _author_box(site: Site) -> str:
    return (
        '<aside class="author-box" data-pagefind-ignore>\n'
        f"<p><strong>{escape(site.author)}</strong> {escape(site.author_line)} "
        '<a href="../../about/">עוד עליי</a></p>\n</aside>'
    )


def _related_section(related: Sequence[Related], site: Site) -> str:
    cards = []
    for item in related:
        post = item.post
        href = f"../../{post_url(post)}"
        image = ""
        if item.cover:
            small = item.cover.sizes[0]
            image = (
                f'<img src="{escape(href + small.file)}" width="{small.width}" '
                f'height="{small.height}" loading="lazy" decoding="async" alt="">'
            )
        cards.append(
            f'<li><a href="{escape(href)}">{image}'
            f'<span class="card-line">{_mark(post.line)}{escape(site.lines[post.line].name)}</span>'
            f'<span class="card-title">{isolate_latin(post.title)}</span></a></li>'
        )
    return (
        '<section class="related" aria-labelledby="related-title" data-pagefind-ignore>\n'
        f'<h2 id="related-title">לקרוא הלאה</h2>\n<ul>\n{chr(10).join(cards)}\n</ul>\n</section>'
    )


def _block(paragraph: str) -> str:
    """A paragraph as ``<p>``, or a "## " heading as ``<h2>``."""
    if is_heading(paragraph):
        return f"<h2>{format_text(paragraph.removeprefix(HEADING_MARK).strip())}</h2>"
    return f"<p>{format_text(paragraph)}</p>"


def photo_gallery(photos: Sequence[Photo], cover: int = 0) -> str:
    """The cover large with two more beside it (one above another on a phone); the
    rest open under "all N photos". Each photo opens at its largest size when tapped.
    """
    order = [cover, *(i for i in range(len(photos)) if i != cover)]
    ordered = [photos[i] for i in order]
    shown = ordered[:FIRST_PHOTOS]
    total = len(ordered)
    html = ['<div class="gallery" data-pagefind-ignore="all">']
    html.append(photo_list(shown, total=total, sizes=(COVER_SIZES, GRID_SIZES), css="photo-grid"))
    if total > FIRST_PHOTOS:
        html.append(
            f'<details class="more-photos">\n<summary>כל {total} התמונות</summary>\n'
            + photo_list(ordered[FIRST_PHOTOS:], start=FIRST_PHOTOS + 1, total=total)
            + "\n</details>"
        )
    html.append("</div>")
    return "\n".join(html)


def photo_list(
    photos: Sequence[Photo],
    start: int = 1,
    total: int | None = None,
    sizes: str | tuple[str, str] = PHOTO_SIZES,
    css: str = "photos",
) -> str:
    """Photos as a list; each opens at its largest size when tapped.

    ``start`` is the number of the first one among ``total``. Only the very first
    loads at once, the rest only when scrolled near. ``sizes`` is the ``sizes``
    attribute, or one for the first photo and one for the others.
    """
    items = []
    total = total or len(photos)
    for number, photo in enumerate(photos, start=start):
        small, large = photo.sizes[0], photo.largest
        srcset = ", ".join(f"{escape(s.file)} {s.width}w" for s in photo.sizes)
        lazy = ' loading="lazy"' if number > 1 else ""
        size = sizes if isinstance(sizes, str) else sizes[0 if number == start else 1]
        items.append(
            f'<li><a href="{escape(large.file)}">'
            f'<img src="{escape(small.file)}" srcset="{srcset}" sizes="{size}"'
            f' width="{small.width}" height="{small.height}"{lazy} decoding="async"'
            f' alt="תמונה {number} מתוך {total}"></a></li>'
        )
    return f'<ul class="{css}" data-count="{len(photos)}">\n' + "\n".join(items) + "\n</ul>"


def _tag_list(tags: Iterable[str], tag_names: Mapping[str, str], site_root: str) -> str:
    items = "".join(
        f'<li><a href="{site_root}{escape(tag_url(tag_names, tag))}">{isolate_latin(tag)}</a></li>'
        for tag in tags
    )
    return f'<ul class="tags" aria-label="{TAGS_TITLE}" data-pagefind-ignore>{items}</ul>'


def _card(href: str, title: str, meta: str) -> str:
    return (
        f'<li><a href="{escape(href)}"><span class="title">{isolate_latin(title)}</span>'
        f'<span class="meta">{meta}</span></a></li>'
    )


def _post_card(post: Post, href: str) -> str:
    return (
        f'<li><a href="{escape(href)}"><span class="title">{isolate_latin(post.title)}</span>'
        f'<span class="meta">{hebrew_date(post.date)}</span></a></li>'
    )
