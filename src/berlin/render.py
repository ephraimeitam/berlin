"""Turn posts into pages. Pure functions: data in, HTML strings out."""

import datetime
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from email.utils import format_datetime
from html import escape
from string import Template
from xml.sax.saxutils import escape as xml_escape

from berlin.content import HEADING_MARK, INTERNAL_TARGET, LABELLED_LINK, Post, is_heading
from berlin.images import Photo, Size
from berlin.site import Offer, Site

LATEST_POSTS = 5
TAGS_TITLE = "נושאים"
MAP_TITLE = "מפה"
ABOUT_TITLE = "אודות"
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
    ``depth`` is how many folders below the site root the page lives (home 0, a line 1,
    an article 2); every link to the site's own files is made relative from it, so the site
    works at any base path and on localhost alike. ``head`` is extra HTML for the page's
    <head>, such as a stylesheet only that page needs. ``description`` and ``image``
    (a photo, its file relative to the site root) are for link previews; ``kind`` is
    the Open Graph type. ``wide`` gives the page the wide column; ``full`` lets it
    draw its own full-width sections. ``current`` is the line (or "map") the header
    marks as where the reader is. ``redirect_to`` makes it a redirect page to that
    address (relative to the site root): it is left out of the sitemap and search.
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
    full: bool = False
    current: str | None = None
    redirect_to: str | None = None


def root(depth: int) -> str:
    """The relative path from a page at ``depth`` back to the site root."""
    return "../" * depth if depth else "./"


def post_url(post: Post) -> str:
    """The post's folder, relative to the site root."""
    return f"{post.line}/{post.slug}/"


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


def format_text(
    text: str, site_root: str = "../../", post_urls: Mapping[str, str] | None = None
) -> str:
    """Escape post text, make links clickable, isolate Latin runs.

    Bare web and email addresses get ``dir="ltr"`` so they read left to right
    inside Hebrew. ``[label](target)`` links keep the label's direction; a
    post's slug as the target links to that post: ``post_urls`` gives its address
    from the site root, and ``site_root`` leads there from the page.
    """
    parts: list[str] = []
    end = 0
    for match in LINK.finditer(text):
        start = match.start()
        if match.group("labelled"):
            parts.append(isolate_latin(text[end:start]))
            parts.append(_labelled_link(match["label"], match["target"], site_root, post_urls))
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


def _labelled_link(
    label: str, target: str, site_root: str, post_urls: Mapping[str, str] | None = None
) -> str:
    internal = INTERNAL_TARGET.match(target)
    if internal:
        slug = internal["slug"]
        href = site_root + (post_urls or {}).get(slug, f"{slug}/")
        return f'<a href="{escape(href)}">{isolate_latin(label)}</a>'
    rel = ' rel="noopener"' if target.startswith(("http://", "https://")) else ""
    return f'<a href="{escape(target)}"{rel}>{isolate_latin(label)}</a>'


def _trim(address: str) -> str:
    while address and (
        address[-1] in TRAILING or (address[-1] == ")" and address.count("(") < address.count(")"))
    ):
        address = address[:-1]
    return address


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
    if page.redirect_to is not None:
        return (
            f'<link rel="canonical" href="{escape(page_url(site, page.redirect_to))}">\n'
            '<meta name="robots" content="noindex">'
        )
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
    """Every page's full address, for search engines; redirect pages are left out."""
    urls = "\n".join(
        f"<url><loc>{xml_escape(page_url(site, page.path))}</loc></url>"
        for page in pages
        if page.redirect_to is None
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n"
    )


def _rss_date(date: datetime.date) -> str:
    return format_datetime(datetime.datetime.combine(date, datetime.time(), datetime.UTC))


def header_links(site: Site, site_root: str, current: str | None = None) -> str:
    """The header's links: the lines in the order of ``site.lines``, then the map.
    The one for ``current`` (a line's key, or "map") is marked as the current page."""
    links = [(key, line.name) for key, line in site.lines.items()]
    links.append(("map", "מפה"))
    return "\n".join(
        f'<a href="{site_root}{key}/"{' aria-current="page"' if key == current else ""}>'
        f"{escape(label)}</a>"
        for key, label in links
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
        main_class="full" if page.full else "wrap wrap-wide" if page.wide else "wrap",
        head=page.head,
        header_links=header_links(site, site_root, page.current),
        footer_links=footer_links(site, site_root),
        site_name=escape(site.name),
        tagline=isolate_latin(site.tagline),
        author=escape(site.author),
        content=page.content,
    )


KIND_PLURALS = {"מקום": "מקומות", "מסלול": "מסלולים", "מדריך": "מדריכים", "טיפ": "טיפים"}


def site_pages(
    site: Site,
    posts: Sequence[Post],
    photos: PhotosByPost | None = None,
    about_photo: Photo | None = None,
) -> list[Page]:
    """Every page of the site: home, search, about, one per line, one per article at
    ``/<line>/<slug>/``, the tag index, one per tag, the map when any post has places,
    and the redirect pages for the old ``/<year>/`` and ``/<year>/<slug>/`` addresses
    (decision 21).

    ``photos`` holds each post's resized photos, keyed by (trip, slug). Every tag a
    post uses must be in ``site.tags``. ``about_photo`` is the author's photo, written
    into ``about/``; the about page and the home page's about section show it.
    """
    photos = photos or {}
    post_urls = {post.slug: post_url(post) for post in posts}
    hero = None
    if site.hero_photo[0] and posts:
        post, photo = _photo_for(site, posts, photos, *site.hero_photo)
        largest = photo.largest
        hero = Size(f"{post_url(post)}{largest.file}", largest.width, largest.height)
    pages = [
        Page(
            "index.html",
            home_content(site, posts, photos, about_photo),
            depth=0,
            description=site.hero_line or (summary(site.intro[0]) if site.intro else site.tagline),
            image=hero,
            full=True,
        ),
        Page(
            "search/index.html",
            search_content(),
            depth=1,
            title="חיפוש",
            head='<link rel="stylesheet" href="../pagefind/pagefind-ui.css">',
            description="חיפוש בכל הכתבות באתר",
        ),
        Page(
            "about/index.html",
            about_content(site, about_photo),
            depth=1,
            title=ABOUT_TITLE,
            description=site.about_lead or site.author_line,
            image=(
                Size(
                    f"about/{about_photo.largest.file}",
                    about_photo.largest.width,
                    about_photo.largest.height,
                )
                if about_photo
                else None
            ),
            full=True,
        ),
    ]
    for post in sorted(posts, key=lambda p: (p.date, p.slug)):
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
                post_content(post, site, post_photos, related, post_urls),
                depth=2,
                title=post.title,
                description=post.lead,
                image=image,
                kind="article",
                wide=True,
                current=post.line,
            )
        )
    for key, line in site.lines.items():
        pages.append(
            Page(
                f"{key}/index.html",
                line_content(site, key, posts, photos),
                depth=1,
                title=line.name,
                head='<script src="../static/lines.js" defer></script>',
                description=summary(line.intro),
                full=True,
                current=key,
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
                map_content(site, posts),
                depth=1,
                title=MAP_TITLE,
                head='<link rel="stylesheet" href="../static/leaflet/leaflet.css">',
                description="כל המקומות מהפוסטים על מפה אחת, וקישור לפוסט על כל אחד",
                current="map",
            )
        )
    pages.extend(redirect_pages(posts))
    return pages


def redirect_pages(posts: Sequence[Post]) -> list[Page]:
    """The old addresses: ``/<year>/`` goes to the home page, ``/<year>/<slug>/`` to the
    article. A trip year is the ``trip`` of a post."""
    pages = [
        redirect_page(f"{year}/index.html", "") for year in sorted({post.trip for post in posts})
    ]
    pages.extend(
        redirect_page(f"{post.trip}/{post.slug}/index.html", post_url(post))
        for post in sorted(posts, key=lambda p: (p.trip, p.slug))
    )
    return pages


def redirect_page(path: str, target: str) -> Page:
    """A page at ``path`` that sends the reader to ``target`` (relative to the site
    root): a meta refresh, a visible link, and for search engines a canonical link and
    ``noindex`` (see ``meta_tags``)."""
    depth = path.count("/")
    href = f"{root(depth)}{target}" if target or depth else "./"
    return Page(
        path,
        f'<p>הכתובת הזאת השתנתה. <a href="{escape(href)}">לעבור לדף החדש</a></p>',
        depth=depth,
        title="הכתובת השתנתה",
        head=f'<meta http-equiv="refresh" content="0; url={escape(href)}">',
        redirect_to=target,
    )


def _photo_for(
    site: Site, posts: Sequence[Post], photos: PhotosByPost, slug: str, file: str
) -> tuple[Post, Photo]:
    """The photo named ``file`` of the post ``slug``, as the home page's settings in
    ``site.py`` name it. A name that does not exist is a mistake in the settings."""
    for post in posts:
        if post.slug == slug:
            names = [path.name for path in post.photos]
            if file not in names:
                raise ValueError(f"site.py: the article '{slug}' has no photo '{file}'")
            return post, photos[(post.trip, post.slug)][names.index(file)]
    raise ValueError(f"site.py: there is no article '{slug}'")


def _find_post(posts: Sequence[Post], slug: str) -> Post:
    for post in posts:
        if post.slug == slug:
            return post
    raise ValueError(f"site.py: there is no article '{slug}'")


def _line_cover(
    line: str, posts: Sequence[Post], photos: PhotosByPost
) -> tuple[Post, Photo] | None:
    """The first article of a line that has a photo, with its cover."""
    for post in line_posts(line, posts):
        cover = cover_photo(post, photos.get((post.trip, post.slug), ()))
        if cover:
            return post, cover
    return None


def map_sketch(posts: Sequence[Post]) -> str:
    """A small drawing of where the places are: a dot in each article's line colour at
    each place, from its real coordinates (no tiles, no streets; decision 14)."""
    spots = [(place.lat, place.lon, post.line) for post in posts for place in post.places]
    width, height, pad = 460, 340, 28
    lats = [lat for lat, _, _ in spots]
    lons = [lon for _, lon, _ in spots]
    stretch = math.cos(math.radians(sum(lats) / len(lats)))
    span_x = max((max(lons) - min(lons)) * stretch, 1e-9)
    span_y = max(max(lats) - min(lats), 1e-9)
    scale = min((width - 2 * pad) / span_x, (height - 2 * pad) / span_y)
    mid_x, mid_y = (max(lons) + min(lons)) / 2, (max(lats) + min(lats)) / 2
    dots = "".join(
        f'<circle class="dot line-{line}" r="8" '
        f'cx="{width / 2 + (lon - mid_x) * stretch * scale:.1f}" '
        f'cy="{height / 2 - (lat - mid_y) * scale:.1f}"/>'
        for lat, lon, line in sorted(spots)
    )
    return (
        f'<svg class="map-sketch" viewBox="0 0 {width} {height}" aria-hidden="true" '
        f'focusable="false">{dots}</svg>'
    )


def home_content(
    site: Site,
    posts: Sequence[Post],
    photos: PhotosByPost | None = None,
    about_photo: Photo | None = None,
) -> str:
    """The home page, as in the approved sketch (docs/PLAN.md §4, Home): a headline over
    a large photo, "מתחילים כאן", the lines as cards, a featured article, three more,
    the map, a short about (with ``about_photo``, when there is one) and the offer. A
    section whose settings in ``site.py`` are empty is left out; so is the offer until
    one is set (decision 22). A slug or photo named there that does not exist raises
    ``ValueError``.
    """
    photos = photos or {}
    parts = []
    if site.headline:
        parts.append(_hero(site, posts, photos))
    start = line_posts("start", posts) if "start" in site.lines else []
    if start:
        cards = "\n".join(
            f'<li><a href="{escape(post_url(post))}">'
            f'<span class="card-kind">{escape(post.kind)}</span>'
            f'<span class="card-title">{isolate_latin(post.title)}</span>'
            f'<span class="card-lead">{isolate_latin(post.lead)}</span></a></li>'
            for post in start
        )
        parts.append(
            '<section class="start-band">\n<div class="wrap wrap-wide start-inner">\n'
            f'<div class="start-head"><p class="eyebrow">{escape(site.lines["start"].name)}</p>\n'
            "<h2>לפני שנוסעים: כמה דברים שכדאי לדעת</h2>\n"
            '<a class="more-link" href="start/">לכל המדריכים</a></div>\n'
            f'<ul class="start-cards">\n{cards}\n</ul>\n</div>\n</section>'
        )
    lines = [key for key in site.lines if key != "start"]
    if lines:
        parts.append(_line_cards(site, lines, posts, photos))
    if site.featured:
        parts.append(_featured(site, _find_post(posts, site.featured), photos))
    if site.more:
        cards = "\n".join(
            _article_card(
                Related(post, cover_photo(post, photos.get((post.trip, post.slug), ()))),
                site,
                "",
                lead=True,
            )
            for post in (_find_post(posts, slug) for slug in site.more)
        )
        parts.append(
            '<section class="wrap wrap-wide home-more">\n<h2>עוד מקומות שאהבתי</h2>\n'
            f'<ul class="more-cards">\n{cards}\n</ul>\n</section>'
        )
    places = sum(len(post.places) for post in posts)
    if places:
        count = "מקום אחד" if places == 1 else f"{places} מקומות"
        parts.append(
            '<section class="map-band">\n<div class="wrap wrap-wide map-inner">\n<div>\n'
            f'<p class="eyebrow">{MAP_TITLE}</p>\n<h2>{count}, כל אחד עם הסיפור שלו</h2>\n'
            "<p>בונים יום בעיר? פתחו את המפה, ראו מה קרוב למה, "
            "ולחצו על נקודה כדי לקרוא עליה.</p>\n"
            '<a class="button button-yellow" href="map/">לפתוח את המפה</a>\n</div>\n'
            f"{map_sketch(posts)}\n</div>\n</section>"
        )
    if site.about_title and site.intro:
        text = "\n".join(f"<p>{isolate_latin(p)}</p>" for p in site.intro)
        image = _about_image(site, about_photo, "about/", "11rem") if about_photo else ""
        parts.append(
            f'<section class="wrap wrap-wide home-about">\n{image}<div>\n'
            '<p class="eyebrow">מי כותב</p>\n'
            f"<h2>{escape(site.about_title)}</h2>\n{text}\n"
            '<a class="more-link" href="about/">עוד עליי</a>\n</div>\n</section>'
        )
    if site.offer:
        parts.append(offer_section(site.offer))
    return "\n".join(parts)


def offer_section(offer: Offer) -> str:
    """The reserved slot for the offer (decision 22), on the home page only. Its link
    is relative to the site root or a full address; a root-absolute one (``/...``)
    would break at any base path but the root and raises ``ValueError``."""
    if offer.href.startswith("/"):
        raise ValueError(f"site.py: the offer's link '{offer.href}' must not start with '/'")
    return (
        '<section class="wrap wrap-wide home-offer">\n<div class="offer">\n<div>\n'
        f"<h2>{isolate_latin(offer.title)}</h2>\n<p>{isolate_latin(offer.text)}</p>\n"
        f'</div>\n<a class="button button-ink" href="{escape(offer.href)}">'
        f"{isolate_latin(offer.label)}</a>\n</div>\n</section>"
    )


def about_content(site: Site, photo: Photo | None = None) -> str:
    """The about page, as in the approved sketch (docs/PLAN.md §4, About): the author's
    photo when there is one, the title and lead, why the site exists, and a "כתבו לי"
    box with a ``mailto:`` link to ``site.email``, left out while no address is set. An
    address that is not an email address raises ``ValueError``."""
    if site.email and not re.fullmatch(EMAIL, site.email):
        raise ValueError(f"site.py: '{site.email}' is not an email address")
    image = _about_image(site, photo, "", "20rem") if photo else ""
    lead = (
        f'<p class="about-lead">{isolate_latin(site.about_lead)}</p>\n' if site.about_lead else ""
    )
    why = ""
    if site.about_why:
        text = "\n".join(f"<p>{isolate_latin(p)}</p>" for p in site.about_why)
        why = f'<div class="about-why">\n<h2>למה האתר הזה</h2>\n{text}\n</div>\n'
    write = ""
    if site.email:
        address = escape(site.email)
        write = (
            '<aside class="write-to-me" aria-labelledby="write-to-me">\n'
            '<p class="eyebrow">כתבו לי</p>\n'
            '<h2 id="write-to-me">שאלה על ברלין? עזרה בתכנון הטיול?</h2>\n'
            "<p>אשמח לשמוע מכם, לענות ולעזור לבנות טיול שמתאים לכם.</p>\n"
            f'<a class="button button-yellow" href="mailto:{address}" dir="ltr">{address}</a>\n'
            "</aside>\n"
        )
    body = (
        f'<section class="wrap wrap-wide about-body">\n{why}{write}</section>'
        if why or write
        else ""
    )
    return (
        f'<section class="wrap wrap-wide about-intro">\n{image}<div>\n'
        f'<p class="eyebrow">{ABOUT_TITLE}</p>\n'
        f"<h1>{escape(site.about_title or ABOUT_TITLE)}</h1>\n{lead}</div>\n</section>\n{body}"
    )


def _about_image(site: Site, photo: Photo, folder: str, width: str) -> str:
    """The author's photo, its files in ``folder`` relative to the page."""
    srcset = ", ".join(f"{escape(folder + size.file)} {size.width}w" for size in photo.sizes)
    small = photo.sizes[0]
    return (
        f'<img class="about-photo" src="{escape(folder + small.file)}" srcset="{srcset}" '
        f'sizes="{width}" width="{small.width}" height="{small.height}" loading="lazy" '
        f'decoding="async" alt="{escape(site.author)}">\n'
    )


def _hero(site: Site, posts: Sequence[Post], photos: PhotosByPost) -> str:
    image = ""
    if site.hero_photo[0]:
        post, photo = _photo_for(site, posts, photos, *site.hero_photo)
        srcset = ", ".join(
            f"{escape(post_url(post) + size.file)} {size.width}w" for size in photo.sizes
        )
        small = photo.sizes[0]
        image = (
            f'<img class="hero-image" src="{escape(post_url(post) + small.file)}" '
            f'srcset="{srcset}" sizes="100vw" width="{small.width}" height="{small.height}" '
            'fetchpriority="high" decoding="async" alt="">\n'
        )
    return (
        f'<section class="hero">\n{image}<div class="wrap wrap-wide hero-inner">\n'
        f'<p class="eyebrow">{isolate_latin(site.tagline)}</p>\n'
        f"<h1>{isolate_latin(site.headline)}</h1>\n"
        f'<p class="hero-line">{isolate_latin(site.hero_line)}</p>\n'
        '<div class="hero-buttons">'
        f'<a class="button button-yellow" href="start/">{escape(site.lines["start"].name)}</a>'
        '<a class="button button-outline" href="map/">כל המקומות על המפה</a>'
        "</div>\n</div>\n</section>"
    )


def _line_cards(
    site: Site, lines: Sequence[str], posts: Sequence[Post], photos: PhotosByPost
) -> str:
    cards = []
    for key in lines:
        line = site.lines[key]
        count = len(line_posts(key, posts))
        label = "כתבה אחת" if count == 1 else f"{count} כתבות"
        found = (
            _photo_for(site, posts, photos, *line.photo)
            if line.photo[0]
            else _line_cover(key, posts, photos)
        )
        image = ""
        if found:
            post, cover = found
            small = cover.sizes[0]
            image = (
                f'<img src="{escape(post_url(post) + small.file)}" width="{small.width}" '
                f'height="{small.height}" loading="lazy" decoding="async" alt="">'
            )
        cards.append(
            f'<li><a class="line-{key}" href="{key}/">{image}<span class="card-body">'
            f'<span class="card-meta"><span class="badge" aria-hidden="true">'
            f'{escape(line.badge)}</span><span class="card-count">{label}</span></span>'
            f'<span class="card-title">{escape(line.name)}</span>'
            f'<span class="card-lead">{isolate_latin(line.intro)}</span></span></a></li>'
        )
    return (
        '<section class="wrap wrap-wide home-lines">\n<p class="eyebrow">קווים לעיר</p>\n'
        "<h2>מה מעניין אתכם?</h2>\n"
        f'<ul class="home-line-cards">\n{chr(10).join(cards)}\n</ul>\n</section>'
    )


def _featured(site: Site, post: Post, photos: PhotosByPost) -> str:
    cover = cover_photo(post, photos.get((post.trip, post.slug), ()))
    image = ""
    if cover:
        large = cover.largest
        srcset = ", ".join(f"{escape(post_url(post) + s.file)} {s.width}w" for s in cover.sizes)
        image = (
            f'<img src="{escape(post_url(post) + cover.sizes[0].file)}" srcset="{srcset}" '
            f'sizes="(min-width: 62rem) 40rem, 100vw" width="{large.width}" '
            f'height="{large.height}" loading="lazy" decoding="async" alt="">'
        )
    chips = "".join(f"<li>{isolate_fact(fact.value)}</li>" for fact in post.facts)
    chip_list = f'<ul class="chips">{chips}</ul>' if chips else ""
    return (
        '<section class="wrap wrap-wide home-featured">\n'
        f'<a class="featured line-{post.line}" href="{escape(post_url(post))}">{image}'
        '<span class="featured-body">'
        f'<span class="card-line">{_mark(post.line)}{escape(post.kind)} מומלץ</span>'
        f"<h2>{isolate_latin(post.title)}</h2>"
        f'<span class="featured-lead">{isolate_latin(post.lead)}</span>{chip_list}'
        "</span></a>\n</section>"
    )


def search_content() -> str:
    """The search page: Pagefind's search box. Pagefind writes its index and its
    script and stylesheet into ``pagefind/`` after the build; only articles are
    indexed, as only they carry ``data-pagefind-body``."""
    return (
        '<header class="post-header">\n<h1>חיפוש</h1>\n'
        '<p class="meta">בכל הכתבות באתר</p>\n</header>\n'
        '<section class="search" aria-label="חיפוש">\n<div id="search"></div>\n'
        '<script src="../pagefind/pagefind-ui.js" defer></script>\n'
        '<script src="../static/search.js" defer></script>\n</section>'
    )


def line_posts(key: str, posts: Sequence[Post]) -> list[Post]:
    """The articles of a line: those whose main line or ``also`` includes it. Articles
    whose main line it is come first; then the newer, then the slug."""
    return sorted(
        (post for post in posts if key in (post.line, *post.also)),
        key=lambda p: (p.line != key, -p.date.toordinal(), p.slug),
    )


def count_words(n: int, one: str, many: str) -> str:
    return one if n == 1 else f"{n} {many}"


def line_content(
    site: Site, key: str, posts: Sequence[Post], photos: PhotosByPost | None = None
) -> str:
    """A line's page (decision 16): a band in its colour with its badge, name, intro
    and counts; buttons that filter the cards by kind (shown by ``static/lines.js``,
    so without JavaScript every card shows); a card for each article; the other lines.
    """
    photos = photos or {}
    line = site.lines[key]
    articles = line_posts(key, posts)
    places = sum(len(post.places) for post in articles)
    counts = [
        f'<div><dd class="count">{len(articles)}</dd>'
        f"<dt>{'כתבה' if len(articles) == 1 else 'כתבות'}</dt></div>"
    ]
    if places:
        label = "מקום על המפה" if places == 1 else "מקומות על המפה"
        counts.append(f'<div><dd class="count">{places}</dd><dt>{label}</dt></div>')
    kinds = [kind for kind in site.kinds if any(post.kind == kind for post in articles)]
    filters = ""
    if len(kinds) > 1:
        buttons = ['<button type="button" aria-pressed="true" data-kind="">הכול</button>']
        buttons += [
            f'<button type="button" aria-pressed="false" data-kind="{escape(kind)}">'
            f"{escape(KIND_PLURALS.get(kind, kind))}</button>"
            for kind in kinds
        ]
        filters = (
            '<div class="filters" role="group" aria-label="סינון לפי סוג" hidden>\n'
            + "\n".join(buttons)
            + "\n</div>"
        )
    map_link = (
        f'<a class="map-link" href="../map/?line={key}">לראות את כולם במפה</a>' if places else ""
    )
    cards = []
    for post in articles:
        cover = cover_photo(post, photos.get((post.trip, post.slug), ()))
        href = f"../{post_url(post)}"
        image = ""
        if cover:
            small = cover.sizes[0]
            image = (
                f'<img src="{escape(href + small.file)}" width="{small.width}" '
                f'height="{small.height}" loading="lazy" decoding="async" alt="">'
            )
        label = " · ".join(filter(None, (post.kind, post.area)))
        cards.append(
            f'<li data-kind="{escape(post.kind)}"><a href="{escape(href)}">{image}'
            f'<span class="card-body"><span class="card-kind">{isolate_latin(label)}</span>'
            f'<span class="card-title">{isolate_latin(post.title)}</span>'
            f'<span class="card-lead">{isolate_latin(post.lead)}</span></span></a></li>'
        )
    others = "\n".join(
        f'<a href="../{other}/" class="line-{other}"><span class="badge">'
        f"{escape(other_line.badge)}</span>{escape(other_line.name)}</a>"
        for other, other_line in site.lines.items()
        if other != key
    )
    return (
        f'<section class="line-band line-{key}">\n<div class="wrap wrap-wide band-inner">\n'
        f'<div class="band-text"><span class="badge badge-large" aria-hidden="true">'
        f"{escape(line.badge)}</span>\n<h1>{escape(line.name)}</h1>\n"
        f'<p class="band-intro">{isolate_latin(line.intro)}</p></div>\n'
        f'<dl class="counts">{"".join(counts)}</dl>\n</div>\n</section>\n'
        f'<div class="wrap wrap-wide line-tools">\n{filters}\n{map_link}\n</div>\n'
        f'<section class="wrap wrap-wide">\n<ul class="line-cards">\n'
        + "\n".join(cards)
        + "\n</ul>\n</section>\n"
        f'<section class="other-lines" aria-labelledby="other-lines-title">\n'
        f'<div class="wrap wrap-wide">\n<h2 id="other-lines-title">עוד קווים</h2>\n'
        f'<nav class="line-links" aria-labelledby="other-lines-title">\n{others}\n</nav>\n'
        "</div>\n</section>"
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
    """One tag's page: its posts, as given (newest first)."""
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
            "lines": [post.line, *post.also],
            "href": f"../{post_url(post)}",
        }
        for post in posts
        for place in post.places
    ]


def map_content(site: Site, posts: Sequence[Post]) -> str:
    """The map page: the map, its data, and every place as a list (newest post first),
    which is all a reader without JavaScript gets."""
    with_places = sorted(
        (post for post in posts if post.places), key=lambda p: (p.date, p.slug), reverse=True
    )
    count = sum(len(post.places) for post in with_places)
    data = json.dumps(map_places(with_places), ensure_ascii=False).replace("</", "<\\/")
    line_names = escape(
        json.dumps({key: line.name for key, line in site.lines.items()}, ensure_ascii=False)
    )
    items = "\n".join(
        f'<li><a href="../{escape(post_url(post))}">{isolate_latin(post.title)}</a>\n<ul>'
        + "".join(f'<li><bdi dir="ltr">{escape(place.name)}</bdi></li>' for place in post.places)
        + "</ul></li>"
        for post in with_places
    )
    return (
        f'<header class="post-header">\n<h1>{MAP_TITLE}</h1>\n'
        f'<p class="meta">{count} מקומות מ-{count_posts(len(with_places))}</p>\n</header>\n'
        '<div id="map" class="map" dir="ltr" role="region" aria-label="מפת המקומות"'
        f' data-lines="{line_names}"></div>\n'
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
    post_urls: Mapping[str, str] | None = None,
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
    parts.append(f'<div class="post-body">\n{_body(post, walk, post_urls)}\n</div>')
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


def _body(post: Post, walk: bool, post_urls: Mapping[str, str] | None = None) -> str:
    """The text. In a walk each heading starts a numbered stop; elsewhere headings
    are plain."""
    if not walk:
        return "\n".join(_block(p, post_urls) for p in post.paragraphs)
    intro: list[str] = []
    stops: list[list[str]] = []
    for paragraph in post.paragraphs:
        if is_heading(paragraph):
            stops.append([_block(paragraph, post_urls)])
        elif stops:
            stops[-1].append(_block(paragraph, post_urls))
        else:
            intro.append(_block(paragraph, post_urls))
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


def _article_card(item: Related, site: Site, site_root: str, lead: bool = False) -> str:
    """A card for an article: its cover, its line, its title and, with ``lead``, its
    lead. ``site_root`` leads from the page to the site root."""
    post = item.post
    href = f"{site_root}{post_url(post)}"
    image = ""
    if item.cover:
        small = item.cover.sizes[0]
        image = (
            f'<img src="{escape(href + small.file)}" width="{small.width}" '
            f'height="{small.height}" loading="lazy" decoding="async" alt="">'
        )
    text = f'<span class="card-lead">{isolate_latin(post.lead)}</span>' if lead else ""
    return (
        f'<li><a href="{escape(href)}">{image}'
        f'<span class="card-line">{_mark(post.line)}{escape(site.lines[post.line].name)}</span>'
        f'<span class="card-title">{isolate_latin(post.title)}</span>{text}</a></li>'
    )


def _related_section(related: Sequence[Related], site: Site) -> str:
    cards = "\n".join(_article_card(item, site, "../../") for item in related)
    return (
        '<section class="related" aria-labelledby="related-title" data-pagefind-ignore>\n'
        f'<h2 id="related-title">לקרוא הלאה</h2>\n<ul>\n{cards}\n</ul>\n</section>'
    )


def _block(paragraph: str, post_urls: Mapping[str, str] | None = None) -> str:
    """A paragraph as ``<p>``, or a "## " heading as ``<h2>``."""
    if is_heading(paragraph):
        heading = format_text(paragraph.removeprefix(HEADING_MARK).strip(), post_urls=post_urls)
        return f"<h2>{heading}</h2>"
    return f"<p>{format_text(paragraph, post_urls=post_urls)}</p>"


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
