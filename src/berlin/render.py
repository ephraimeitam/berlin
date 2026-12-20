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

# The photo grid is the full screen width on a phone and two columns of a 40rem
# column from 40rem up (static/style.css), so a photo is never shown wider than this.
PHOTO_SIZES = "(min-width: 40rem) 20rem, 100vw"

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
        for i, post in enumerate(trip.posts):
            previous = trip.posts[i - 1] if i > 0 else None
            following = trip.posts[i + 1] if i + 1 < len(trip.posts) else None
            post_photos = photos.get((post.trip, post.slug), ())
            image = None
            if post_photos:
                largest = post_photos[0].largest
                image = Size(f"{post_url(post)}{largest.file}", largest.width, largest.height)
            pages.append(
                Page(
                    f"{post_url(post)}index.html",
                    post_content(post, previous, following, post_photos, site.tags),
                    depth=2,
                    title=post.title,
                    description=opening(post),
                    image=image,
                    kind="article",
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


def post_content(
    post: Post,
    previous: Post | None,
    following: Post | None,
    photos: Sequence[Photo] = (),
    tag_names: Mapping[str, str] | None = None,
) -> str:
    """The post's page. ``tag_names`` gives each of its tags' address names."""
    meta = (
        f'<time datetime="{post.date.isoformat()}">{hebrew_date(post.date)}</time>'
        f' · <a href="../">{escape(trip_title(post.trip))}</a>'
    )
    body = "\n".join(_block(p) for p in post.paragraphs)
    parts = [
        # Search indexes the title and text only (data-pagefind-body / -ignore).
        "<article data-pagefind-body>",
        f'<header class="post-header">\n<h1>{isolate_latin(post.title)}</h1>\n'
        f'<p class="meta" data-pagefind-ignore>{meta}</p>\n</header>',
        f'<div class="post-body">\n{body}\n</div>',
    ]
    if photos:
        parts.append(photo_list(photos))
    if post.tags:
        parts.append(_tag_list(post.tags, tag_names or {}, "../../"))
    if previous or following:
        links = []
        if previous:
            links.append(_nav_link(previous, "prev", "→ הפוסט הקודם"))
        if following:
            links.append(_nav_link(following, "next", "הפוסט הבא ←"))
        parts.append(
            '<nav class="post-nav" aria-label="פוסטים נוספים בנסיעה" data-pagefind-ignore>\n'
            f"{''.join(links)}\n</nav>"
        )
    parts.append("</article>")
    return "\n".join(parts)


def _block(paragraph: str) -> str:
    """A paragraph as ``<p>``, or a "## " heading as ``<h2>``."""
    if is_heading(paragraph):
        return f"<h2>{format_text(paragraph.removeprefix(HEADING_MARK).strip())}</h2>"
    return f"<p>{format_text(paragraph)}</p>"


def photo_list(photos: Sequence[Photo]) -> str:
    """The post's photos; each opens at its largest size when tapped.

    The first loads at once, the rest only when scrolled near.
    """
    items = []
    total = len(photos)
    for number, photo in enumerate(photos, start=1):
        small, large = photo.sizes[0], photo.largest
        srcset = ", ".join(f"{escape(s.file)} {s.width}w" for s in photo.sizes)
        lazy = ' loading="lazy"' if number > 1 else ""
        items.append(
            f'<li><a href="{escape(large.file)}">'
            f'<img src="{escape(small.file)}" srcset="{srcset}" sizes="{PHOTO_SIZES}"'
            f' width="{small.width}" height="{small.height}"{lazy} decoding="async"'
            f' alt="תמונה {number} מתוך {total}"></a></li>'
        )
    return '<ul class="photos" data-pagefind-ignore="all">\n' + "\n".join(items) + "\n</ul>"


def _tag_list(tags: Iterable[str], tag_names: Mapping[str, str], site_root: str) -> str:
    items = "".join(
        f'<li><a href="{site_root}{escape(tag_url(tag_names, tag))}">{isolate_latin(tag)}</a></li>'
        for tag in tags
    )
    return f'<ul class="tags" aria-label="{TAGS_TITLE}" data-pagefind-ignore>{items}</ul>'


def _nav_link(post: Post, rel: str, label: str) -> str:
    return (
        f'<a class="{rel}" href="../{escape(post.slug)}/" rel="{rel}">'
        f'<span class="label">{label}</span><span>{isolate_latin(post.title)}</span></a>'
    )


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
