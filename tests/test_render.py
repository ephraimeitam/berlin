import datetime
import json
import re
import unittest
import xml.etree.ElementTree as ET

from berlin.content import Place, Post
from berlin.images import Photo, Size
from berlin.render import (
    Page,
    feed_xml,
    footer_links,
    format_text,
    group_tags,
    group_trips,
    header_links,
    hebrew_date,
    isolate_latin,
    map_content,
    opening,
    photo_list,
    post_content,
    render_page,
    root,
    site_pages,
    sitemap_xml,
    summary,
)
from berlin.site import SITE as REAL_SITE
from berlin.site import Site

TEMPLATE = (
    "<title>$title</title>$meta$head"
    '<a href="$root">$site_name</a><p>$tagline</p>$content<p>$author</p>'
)
SITE = Site(
    name="אתר",
    tagline="Ich bin ein Berliner, פעם בשנה",
    author="אפרים",
    intro=("שלום",),
    url="https://example.org/berlin/",
    tags={"פארקים": "parks", "שכונות": "neighbourhoods"},
)


def make_post(
    slug: str,
    date: str,
    trip: str | None = None,
    title: str = "כותרת",
    paragraphs: tuple[str, ...] = ("טקסט",),
    tags: tuple[str, ...] = (),
    places: tuple[Place, ...] = (),
) -> Post:
    day = datetime.date.fromisoformat(date)
    return Post(
        slug=slug,
        title=title,
        date=day,
        trip=trip or str(day.year),
        tags=tags,
        places=places,
        paragraphs=paragraphs,
        photos=(),
        line="walks",
        kind="מקום",
        lead="פתיח.",
        checked="2024-07",
    )


class RootTest(unittest.TestCase):
    def test_home_is_its_own_root(self) -> None:
        self.assertEqual(root(0), "./")

    def test_deeper_pages_climb_back(self) -> None:
        self.assertEqual(root(1), "../")
        self.assertEqual(root(2), "../../")


class IsolateLatinTest(unittest.TestCase):
    def test_wraps_a_latin_phrase(self) -> None:
        self.assertEqual(
            isolate_latin("Ich bin ein Berliner, פעם בשנה"),
            '<bdi dir="ltr">Ich bin ein Berliner</bdi>, פעם בשנה',
        )

    def test_keeps_german_letters_in_the_run(self) -> None:
        self.assertEqual(
            isolate_latin("ברחוב auguststraße 14 ליד Hackesche Höfe."),
            'ברחוב <bdi dir="ltr">auguststraße 14</bdi> ליד <bdi dir="ltr">Hackesche Höfe</bdi>.',
        )

    def test_leaves_hebrew_alone(self) -> None:
        self.assertEqual(isolate_latin("פעם בשנה"), "פעם בשנה")

    def test_escapes_without_breaking_entities(self) -> None:
        self.assertEqual(
            isolate_latin("<b> & don't"),
            '&lt;<bdi dir="ltr">b</bdi>&gt; &amp; <bdi dir="ltr">don&#x27;t</bdi>',
        )


class FormatTextTest(unittest.TestCase):
    def test_links_a_url_left_to_right(self) -> None:
        self.assertEqual(
            format_text("אתר: https://www.thf-berlin.de/"),
            'אתר: <a href="https://www.thf-berlin.de/" dir="ltr" rel="noopener">'
            "https://www.thf-berlin.de/</a>",
        )

    def test_sentence_punctuation_is_not_part_of_the_url(self) -> None:
        html = format_text("ראו https://example.de/a. ועוד (https://example.de/b), סוף")

        self.assertIn('href="https://example.de/a"', html)
        self.assertIn('href="https://example.de/b"', html)
        self.assertIn("</a>. ועוד (", html)
        self.assertIn("</a>), סוף", html)

    def test_keeps_balanced_parentheses_in_a_url(self) -> None:
        html = format_text("https://de.wikipedia.org/wiki/Tempelhof_(Berlin)")

        self.assertIn('href="https://de.wikipedia.org/wiki/Tempelhof_(Berlin)"', html)

    def test_url_ends_at_a_hebrew_letter(self) -> None:
        html = format_text("https://example.de/xבסוף")

        self.assertIn('href="https://example.de/x"', html)
        self.assertTrue(html.endswith("</a>בסוף"))

    def test_links_an_email_address(self) -> None:
        self.assertEqual(
            format_text("כתבו ל-info@kaj-berlin.de."),
            'כתבו ל-<a href="mailto:info@kaj-berlin.de" dir="ltr">info@kaj-berlin.de</a>.',
        )

    def test_escapes_html_in_text_and_urls(self) -> None:
        html = format_text('a < b & c https://example.de/?a=1&b=2"x')

        self.assertNotIn("<b", html.replace("<bdi", "").replace("</bdi", ""))
        self.assertIn("&lt;", html)
        self.assertIn('href="https://example.de/?a=1&amp;b=2"', html)
        self.assertNotIn('2"x', html)

    def test_labelled_web_link_keeps_its_hebrew_label(self) -> None:
        self.assertEqual(
            format_text("[לאתר האוסף](https://www.sammlung-boros.de/)."),
            '<a href="https://www.sammlung-boros.de/" rel="noopener">לאתר האוסף</a>.',
        )

    def test_labelled_link_to_another_post_is_relative(self) -> None:
        self.assertEqual(
            format_text("([לפוסט](2024/haus-der-liebe))"),
            '(<a href="../../2024/haus-der-liebe/">לפוסט</a>)',
        )

    def test_labelled_mailto_link(self) -> None:
        self.assertEqual(
            format_text("[כתבו לנו](mailto:info@kaj-berlin.de)"),
            '<a href="mailto:info@kaj-berlin.de">כתבו לנו</a>',
        )

    def test_label_is_escaped(self) -> None:
        html = format_text("[<b>](https://a.de/?x=1&y=2)")

        self.assertIn('href="https://a.de/?x=1&amp;y=2"', html)
        self.assertIn("&lt;", html)
        self.assertNotIn("<b>", html)

    def test_isolates_latin_outside_links(self) -> None:
        self.assertEqual(
            format_text("הלכנו ל-Tempelhofer Feld, ושם"),
            'הלכנו ל-<bdi dir="ltr">Tempelhofer Feld</bdi>, ושם',
        )


class DatesTest(unittest.TestCase):
    def test_hebrew_date(self) -> None:
        self.assertEqual(hebrew_date(datetime.date(2024, 7, 28)), "28 ביולי 2024")
        self.assertEqual(hebrew_date(datetime.date(2023, 3, 1)), "1 במרץ 2023")


class GroupTripsTest(unittest.TestCase):
    def test_trips_newest_first_and_posts_in_date_order(self) -> None:
        posts = [
            make_post("b", "2024-07-30"),
            make_post("old", "2023-05-14"),
            make_post("a", "2024-07-28"),
        ]

        trips = group_trips(posts)

        self.assertEqual([t.year for t in trips], ["2024", "2023"])
        self.assertEqual([p.slug for p in trips[0].posts], ["a", "b"])

    def test_trip_comes_from_the_post_not_the_date(self) -> None:
        trips = group_trips([make_post("late", "2025-01-03", trip="2024")])

        self.assertEqual(trips[0].year, "2024")


class PostContentTest(unittest.TestCase):
    def test_title_date_trip_paragraphs_and_tags(self) -> None:
        post = make_post(
            "tempelhof",
            "2024-07-28",
            title="טמפלהוף",
            paragraphs=("אחת\nשורה", "שתיים"),
            tags=("פארקים",),
        )

        html = post_content(post, None, None, tag_names=SITE.tags)

        self.assertIn("<h1>טמפלהוף</h1>", html)
        self.assertIn('<time datetime="2024-07-28">28 ביולי 2024</time>', html)
        self.assertIn('<a href="../">ברלין 2024</a>', html)
        self.assertIn("<p>אחת\nשורה</p>\n<p>שתיים</p>", html)
        self.assertIn('<ul class="tags" aria-label="נושאים" data-pagefind-ignore>', html)
        self.assertIn('<li><a href="../../tags/parks/">פארקים</a></li>', html)
        self.assertNotIn("post-nav", html)

    def test_previous_and_next_link_to_sibling_folders(self) -> None:
        html = post_content(
            make_post("b", "2024-07-29"),
            make_post("a", "2024-07-28", title="קודם"),
            make_post("c", "2024-07-30", title="הבא"),
        )

        self.assertIn('<a class="prev" href="../a/" rel="prev">', html)
        self.assertIn('<a class="next" href="../c/" rel="next">', html)

    def test_search_indexes_only_the_title_and_text(self) -> None:
        html = post_content(
            make_post("b", "2024-07-29", tags=("פארקים",)),
            make_post("a", "2024-07-28"),
            None,
            tag_names=SITE.tags,
        )

        self.assertIn("<article data-pagefind-body>", html)
        self.assertIn('<p class="meta" data-pagefind-ignore>', html)
        self.assertIn('<ul class="tags" aria-label="נושאים" data-pagefind-ignore>', html)
        self.assertIn('aria-label="פוסטים נוספים בנסיעה" data-pagefind-ignore>', html)

    def test_search_skips_photos_and_their_alt_text(self) -> None:
        photo = Photo((Size("01-800.jpg", 800, 600),))

        self.assertIn('<ul class="photos" data-pagefind-ignore="all">', photo_list([photo]))

    def test_escapes_the_title(self) -> None:
        html = post_content(make_post("x", "2024-07-28", title="<script>"), None, None)

        self.assertIn("&lt;", html)
        self.assertNotIn("<script", html)


class HeadingRenderTest(unittest.TestCase):
    def test_a_heading_paragraph_becomes_an_h2_and_the_rest_stays_a_paragraph(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("פתיחה", "## הר השטן", "טקסט"))

        html = post_content(post, None, None)

        self.assertIn("<p>פתיחה</p>\n<h2>הר השטן</h2>\n<p>טקסט</p>", html)
        self.assertNotIn("##", html)

    def test_a_heading_is_escaped_and_isolates_latin_runs(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("## Teufelsberg & <b>",))

        html = post_content(post, None, None)

        self.assertIn(
            '<h2><bdi dir="ltr">Teufelsberg</bdi> &amp; &lt;<bdi dir="ltr">b</bdi>&gt;</h2>', html
        )

    def test_a_hash_inside_a_paragraph_stays_text(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("זה # לא כותרת",))

        self.assertIn("<p>זה # לא כותרת</p>", post_content(post, None, None))

    def test_the_description_skips_headings(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("## כותרת", "פתיחה. עוד."))

        self.assertEqual(opening(post), "פתיחה. עוד.")


class PhotoListTest(unittest.TestCase):
    def setUp(self) -> None:
        self.photos = [
            Photo((Size("01-800.jpg", 800, 600), Size("01-1600.jpg", 1600, 1200))),
            Photo((Size("02-600.jpg", 600, 800),)),
        ]

    def test_srcset_sizes_and_dimensions(self) -> None:
        html = photo_list(self.photos)

        self.assertIn('srcset="01-800.jpg 800w, 01-1600.jpg 1600w"', html)
        self.assertIn('sizes="(min-width: 40rem) 20rem, 100vw"', html)
        self.assertIn('src="01-800.jpg"', html)
        self.assertIn('width="800" height="600"', html)
        self.assertIn('srcset="02-600.jpg 600w"', html)

    def test_tapping_opens_the_largest_size(self) -> None:
        html = photo_list(self.photos)

        self.assertIn('<a href="01-1600.jpg">', html)
        self.assertIn('<a href="02-600.jpg">', html)

    def test_only_photos_after_the_first_load_lazily(self) -> None:
        first, second = photo_list(self.photos).split("</li>")[:2]

        self.assertNotIn("loading=", first)
        self.assertIn('loading="lazy"', second)

    def test_every_photo_has_alt_text(self) -> None:
        html = photo_list(self.photos)

        self.assertIn('alt="תמונה 1 מתוך 2"', html)
        self.assertIn('alt="תמונה 2 מתוך 2"', html)

    def test_post_without_photos_has_no_photo_list(self) -> None:
        self.assertNotIn("photos", post_content(make_post("a", "2024-07-28"), None, None))


class GroupTagsTest(unittest.TestCase):
    def test_tags_in_name_order_posts_newest_first(self) -> None:
        old = make_post("old", "2023-05-14", tags=("שכונות", "אגמים"))
        new = make_post("new", "2024-07-28", tags=("אגמים",))

        tags = group_tags([old, new])

        self.assertEqual(list(tags), ["אגמים", "שכונות"])
        self.assertEqual(tags["אגמים"], (new, old))


class MapContentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old = make_post(
            "old", "2023-05-14", title="ישן", places=(Place("Tempelhofer Feld", 52.473, 13.4039),)
        )
        self.new = make_post(
            "new",
            "2024-07-28",
            title="חדש",
            places=(Place("Admiralbrücke", 52.4953, 13.4151), Place("</script>", 52.5, 13.4)),
        )
        self.html = map_content([self.old, self.new, make_post("none", "2024-07-29")])

    def places(self) -> list[dict[str, object]]:
        match = re.search(r'<script type="application/json" id="places">(.*?)</script>', self.html)
        assert match is not None
        data = json.loads(match.group(1))
        assert isinstance(data, list)
        return data

    def test_data_has_every_place_with_its_post(self) -> None:
        self.assertEqual(
            [(p["name"], p["href"], p["post"]) for p in self.places()],
            [
                ("Admiralbrücke", "../2024/new/", "חדש"),
                ("</script>", "../2024/new/", "חדש"),
                ("Tempelhofer Feld", "../2023/old/", "ישן"),
            ],
        )
        self.assertEqual(self.places()[2]["lat"], 52.473)

    def test_a_place_name_cannot_end_the_data_script(self) -> None:
        self.assertEqual(self.html.count("</script>"), 3)

    def test_list_works_without_javascript_newest_post_first(self) -> None:
        self.assertIn("3 מקומות מ-2 פוסטים", self.html)
        self.assertLess(
            self.html.index('<li><a href="../2024/new/">'),
            self.html.index('<li><a href="../2023/old/">'),
        )
        self.assertIn('<ul><li><bdi dir="ltr">Tempelhofer Feld</bdi></li></ul>', self.html)
        self.assertNotIn("2024/none/", self.html)

    def test_loads_leaflet_and_the_map_script_from_the_site(self) -> None:
        self.assertIn('<div id="map" class="map" dir="ltr"', self.html)
        self.assertIn('<script src="../static/leaflet/leaflet.js" defer></script>', self.html)
        self.assertIn('<script src="../static/map.js" defer></script>', self.html)


class SitePagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.posts = [
            make_post("old", "2023-05-14", title="ישן", tags=("שכונות", "פארקים")),
            make_post("a", "2024-07-28", title="ראשון", tags=("פארקים",)),
            make_post("b", "2024-07-30", title="שני"),
        ]
        self.pages = {page.path: page for page in site_pages(SITE, self.posts)}

    def test_one_home_one_page_per_trip_and_per_post(self) -> None:
        self.assertEqual(
            sorted(self.pages),
            [
                "2023/index.html",
                "2023/old/index.html",
                "2024/a/index.html",
                "2024/b/index.html",
                "2024/index.html",
                "index.html",
                "tags/index.html",
                "tags/neighbourhoods/index.html",
                "tags/parks/index.html",
            ],
        )

    def test_depths_match_paths(self) -> None:
        for path, page in self.pages.items():
            self.assertEqual(page.depth, path.count("/"), path)

    def test_home_lists_trips_newest_first_and_latest_posts(self) -> None:
        home = self.pages["index.html"].content

        self.assertLess(home.index('href="2024/"'), home.index('href="2023/"'))
        self.assertIn("2 פוסטים", home)
        self.assertIn("פוסט אחד", home)
        self.assertLess(home.index('href="2024/b/"'), home.index('href="2024/a/"'))

    def test_trip_page_links_to_its_posts_in_order(self) -> None:
        trip = self.pages["2024/index.html"].content

        self.assertLess(trip.index('href="a/"'), trip.index('href="b/"'))
        self.assertNotIn("old", trip)

    def test_previous_and_next_stay_within_the_trip(self) -> None:
        self.assertNotIn("post-nav", self.pages["2023/old/index.html"].content)
        self.assertIn('href="../b/"', self.pages["2024/a/index.html"].content)

    def test_tag_page_lists_its_posts_newest_first_across_trips(self) -> None:
        page = self.pages["tags/parks/index.html"]
        parks = page.content

        self.assertEqual(page.title, "פארקים")
        self.assertIn("<h1>פארקים</h1>", parks)
        self.assertIn("2 פוסטים", parks)
        self.assertLess(parks.index('href="../../2024/a/"'), parks.index('href="../../2023/old/"'))
        self.assertNotIn("2024/b/", parks)
        self.assertIn('<a href="../">כל הנושאים</a>', parks)

    def test_tag_index_lists_every_tag_with_its_count(self) -> None:
        index = self.pages["tags/index.html"].content

        self.assertIn("2 נושאים", index)
        self.assertIn('href="parks/"', index)
        self.assertIn('href="neighbourhoods/"', index)
        self.assertIn("פוסט אחד", index)

    def test_home_links_to_the_tags(self) -> None:
        home = self.pages["index.html"].content

        self.assertIn('<a href="tags/parks/">פארקים</a>', home)
        self.assertIn('href="tags/"', home)

    def test_no_tag_pages_without_tags(self) -> None:
        pages = site_pages(SITE, [make_post("a", "2024-07-28")])

        self.assertFalse(any(page.path.startswith("tags/") for page in pages))
        self.assertNotIn("tags/", pages[0].content)

    def test_no_map_without_places(self) -> None:
        self.assertNotIn("map/index.html", self.pages)
        self.assertNotIn('href="map/"', self.pages["index.html"].content)

    def test_map_page_and_home_link_when_a_post_has_places(self) -> None:
        post = make_post("a", "2024-07-28", places=(Place("Teufelsberg", 52.4977, 13.243),))
        pages = {page.path: page for page in site_pages(SITE, [post])}

        page = pages["map/index.html"]
        self.assertEqual((page.depth, page.title), (1, "מפה"))
        self.assertIn('href="../static/leaflet/leaflet.css"', page.head)
        self.assertIn('href="map/"', pages["index.html"].content)

    def test_home_has_the_search_box(self) -> None:
        home = self.pages["index.html"]

        self.assertIn('<div id="search"></div>', home.content)
        self.assertIn('<script src="pagefind/pagefind-ui.js" defer></script>', home.content)
        self.assertIn('<script src="static/search.js" defer></script>', home.content)
        self.assertEqual(home.head, '<link rel="stylesheet" href="pagefind/pagefind-ui.css">')

    def test_home_without_posts_has_only_the_intro(self) -> None:
        (home,) = site_pages(SITE, [])

        self.assertNotIn("search", home.content)
        self.assertEqual(home.head, "")

        self.assertIn("שלום", home.content)
        self.assertNotIn("cards", home.content)


class RenderPageTest(unittest.TestCase):
    def test_home_page_title_is_the_site_name(self) -> None:
        html = render_page(TEMPLATE, Page("index.html", "<p>x</p>", depth=0), SITE)

        self.assertIn("<title>אתר</title>", html)
        self.assertIn('href="./"', html)
        self.assertIn("<p>x</p>", html)

    def test_page_title_comes_before_the_site_name(self) -> None:
        html = render_page(TEMPLATE, Page("a/b/index.html", "", depth=2, title="טמפלהוף"), SITE)

        self.assertIn("<title>טמפלהוף · אתר</title>", html)
        self.assertIn('href="../../"', html)

    def test_escapes_text_but_not_content(self) -> None:
        site = Site(name="A & B", tagline="", author="<x>", intro=(), url="https://a.b/")

        html = render_page(TEMPLATE, Page("index.html", "<em>ok</em>", depth=0, title="<i>"), site)

        self.assertIn("<title>&lt;i&gt; · A &amp; B</title>", html)
        self.assertIn("<p>&lt;x&gt;</p>", html)
        self.assertIn("<em>ok</em>", html)


class NavigationTest(unittest.TestCase):
    def test_header_links_are_start_the_four_lines_and_the_map(self) -> None:
        links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', header_links(REAL_SITE, "../"))

        self.assertEqual(
            links,
            [
                ("../start/", "מתחילים כאן"),
                ("../jewish/", "ברלין היהודית"),
                ("../nature/", "אגמים, יערות וטבע"),
                ("../art/", "אמנות ומוזיאונים"),
                ("../walks/", "מסלולים ושכונות"),
                ("../map/", "מפה"),
            ],
        )

    def test_footer_links(self) -> None:
        links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', footer_links(REAL_SITE, "./"))

        self.assertEqual(
            links,
            [
                ("./start/", "מתחילים כאן"),
                ("./map/", "מפה"),
                ("./about/", "אודות וקשר"),
                ("./feed.xml", "RSS"),
            ],
        )

    def test_page_template_gets_the_links_relative_to_its_depth(self) -> None:
        html = render_page(
            "$header_links|$footer_links", Page("a/b/index.html", "", depth=2), REAL_SITE
        )

        self.assertIn('href="../../start/"', html)
        self.assertIn('href="../../about/"', html)


class DescriptionTest(unittest.TestCase):
    def test_short_text_is_kept_as_plain_text(self) -> None:
        self.assertEqual(summary("ראו [לאתר](https://x.de/)  עכשיו\nכאן"), "ראו לאתר עכשיו כאן")

    def test_long_text_is_cut_at_a_word(self) -> None:
        text = summary("מילה " * 50, length=20)

        self.assertEqual(text, "מילה מילה מילה מילה…")

    def test_opening_runs_across_paragraphs(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("קצר.", "עוד משפט."))

        self.assertEqual(opening(post), "קצר. עוד משפט.")


class MetaTagsTest(unittest.TestCase):
    def setUp(self) -> None:
        photo = Photo((Size("01-800.jpg", 800, 600), Size("01-1600.jpg", 1600, 1200)))
        self.with_photo = make_post(
            "a", "2024-07-28", title="עם & תמונה", paragraphs=("טקסט <ראשון>",)
        )
        self.without = make_post("b", "2024-07-29", title="בלי")
        self.pages = {
            page.path: page
            for page in site_pages(SITE, [self.with_photo, self.without], {("2024", "a"): (photo,)})
        }

    def html(self, path: str) -> str:
        return render_page(TEMPLATE, self.pages[path], SITE)

    def test_post_with_a_photo(self) -> None:
        html = self.html("2024/a/index.html")

        self.assertIn('<meta name="description" content="טקסט &lt;ראשון&gt;">', html)
        self.assertIn('<meta property="og:type" content="article">', html)
        self.assertIn('<meta property="og:title" content="עם &amp; תמונה">', html)
        self.assertIn('<meta property="og:url" content="https://example.org/berlin/2024/a/">', html)
        self.assertIn('<link rel="canonical" href="https://example.org/berlin/2024/a/">', html)
        self.assertIn('<meta property="og:locale" content="he_IL">', html)
        self.assertIn(
            '<meta property="og:image" content="https://example.org/berlin/2024/a/01-1600.jpg">',
            html,
        )
        self.assertIn('<meta property="og:image:width" content="1600">', html)
        self.assertIn('href="../../feed.xml"', html)

    def test_post_without_photos_has_no_image(self) -> None:
        html = self.html("2024/b/index.html")

        self.assertNotIn("og:image", html)
        self.assertNotIn("twitter:card", html)

    def test_every_page_has_a_description_and_its_own_address(self) -> None:
        for path, page in self.pages.items():
            with self.subTest(page=path):
                self.assertTrue(page.description)
                html = self.html(path)
                url = "https://example.org/berlin/" + path.removesuffix("index.html")
                self.assertIn(f'<meta property="og:url" content="{url}">', html)
        self.assertIn('<meta property="og:type" content="website">', self.html("index.html"))
        self.assertIn('href="./feed.xml"', self.html("index.html"))


class FeedAndSitemapTest(unittest.TestCase):
    def test_feed_lists_every_post_newest_first(self) -> None:
        posts = [
            make_post("old", "2023-05-14", title="ישן & טוב", paragraphs=("פתיחה <ישנה>",)),
            make_post("new", "2024-07-28", title="חדש"),
        ]

        channel = ET.fromstring(feed_xml(SITE, posts)).find("channel")
        assert channel is not None
        items = channel.findall("item")

        self.assertEqual(channel.findtext("link"), "https://example.org/berlin/")
        self.assertEqual(channel.findtext("language"), "he")
        self.assertEqual([i.findtext("title") for i in items], ["חדש", "ישן & טוב"])
        self.assertEqual(items[1].findtext("link"), "https://example.org/berlin/2023/old/")
        self.assertEqual(items[1].findtext("pubDate"), "Sun, 14 May 2023 00:00:00 +0000")
        self.assertEqual(items[1].findtext("description"), "פתיחה <ישנה>")

    def test_feed_without_posts_is_valid(self) -> None:
        channel = ET.fromstring(feed_xml(SITE, [])).find("channel")
        assert channel is not None

        self.assertEqual(channel.findall("item"), [])

    def test_sitemap_lists_every_page(self) -> None:
        pages = site_pages(SITE, [make_post("a", "2024-07-28")])

        root_element = ET.fromstring(sitemap_xml(SITE, pages))
        namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        urls = [loc.text for loc in root_element.iter(f"{namespace}loc")]

        self.assertEqual(
            urls,
            [
                "https://example.org/berlin/",
                "https://example.org/berlin/2024/",
                "https://example.org/berlin/2024/a/",
            ],
        )


if __name__ == "__main__":
    unittest.main()
