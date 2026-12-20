import datetime
import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from berlin.content import Fact, Place, Post
from berlin.images import Photo, Size
from berlin.render import (
    Page,
    Related,
    checked_label,
    cover_photo,
    feed_xml,
    footer_links,
    format_text,
    group_tags,
    header_links,
    hebrew_date,
    isolate_latin,
    map_content,
    opening,
    photo_gallery,
    photo_list,
    post_content,
    post_url,
    redirect_pages,
    related_posts,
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
    tags={"פארקים": "parks", "שכונות": "neighbourhoods", "אגמים": "lakes", "טבע": "nature"},
    lines=REAL_SITE.lines,
    kinds=REAL_SITE.kinds,
    author_line="שורה על המחבר.",
)


def make_post(
    slug: str,
    date: str,
    trip: str | None = None,
    title: str = "כותרת",
    paragraphs: tuple[str, ...] = ("טקסט",),
    tags: tuple[str, ...] = (),
    places: tuple[Place, ...] = (),
    line: str = "walks",
    also: tuple[str, ...] = (),
    kind: str = "מקום",
    area: str | None = None,
    facts: tuple[Fact, ...] = (),
    photos: tuple[Path, ...] = (),
    cover: str | None = None,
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
        photos=photos,
        line=line,
        also=also,
        kind=kind,
        lead="פתיח.",
        checked="2024-07",
        area=area,
        facts=facts,
        cover=cover,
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
            format_text(
                "([לפוסט](haus-der-liebe))", post_urls={"haus-der-liebe": "jewish/haus-der-liebe/"}
            ),
            '(<a href="../../jewish/haus-der-liebe/">לפוסט</a>)',
        )

    def test_labelled_link_to_another_post_without_its_address_falls_back_to_the_slug(self) -> None:
        self.assertEqual(
            format_text("[לפוסט](haus-der-liebe)"), '<a href="../../haus-der-liebe/">לפוסט</a>'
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


class PostContentTest(unittest.TestCase):
    def test_title_date_trip_paragraphs_and_tags(self) -> None:
        post = make_post(
            "tempelhof",
            "2024-07-28",
            title="טמפלהוף",
            paragraphs=("אחת\nשורה", "שתיים"),
            tags=("פארקים",),
        )

        html = post_content(post, SITE)

        self.assertIn("<h1>טמפלהוף</h1>", html)
        self.assertIn("<p>אחת\nשורה</p>\n<p>שתיים</p>", html)
        self.assertIn('<ul class="tags" aria-label="נושאים" data-pagefind-ignore>', html)
        self.assertIn('<li><a href="../../tags/parks/">פארקים</a></li>', html)
        self.assertNotIn("post-nav", html)
        self.assertNotIn("הפוסט הבא", html)

    def test_shows_the_line_kind_lead_author_and_checked_month(self) -> None:
        post = make_post("a", "2024-07-28", line="jewish", also=("nature",), kind="מדריך")

        html = post_content(post, SITE)

        self.assertIn('<a href="../../jewish/">ברלין היהודית</a> ‹ מדריך', html)
        self.assertIn('<p class="lead">פתיח.</p>', html)
        self.assertIn('<span class="mark line-jewish"', html)
        self.assertIn('<span class="mark line-nature"', html)
        self.assertIn("ברלין היהודית · אגמים, יערות וטבע", html)
        self.assertIn("<span>אפרים</span>", html)
        self.assertIn("נבדק בשטח ביולי 2024", html)

    def test_no_publication_date_anywhere(self) -> None:
        post = make_post(
            "a",
            "2024-07-28",
            places=(Place("X", 52.0, 13.0),),
            facts=(Fact("משך", "שעה"),),
            tags=("פארקים",),
        )
        other = make_post("b", "2023-05-14")

        html = post_content(post, SITE, related=[Related(other, None)])

        for forbidden in ("<time", "2024-07-28", "28 ביולי", "2023-05-14", "14 במאי", "datetime"):
            self.assertNotIn(forbidden, html)

    def test_checked_label_names_the_month(self) -> None:
        self.assertEqual(checked_label("2026-07"), "נבדק בשטח ביולי 2026")
        self.assertEqual(checked_label("2025-01"), "נבדק בשטח בינואר 2025")

    def test_search_indexes_only_the_title_and_text(self) -> None:
        post = make_post(
            "b",
            "2024-07-29",
            tags=("פארקים",),
            places=(Place("X", 52.0, 13.0),),
            facts=(Fact("משך", "שעה"),),
        )

        html = post_content(post, SITE, related=[Related(make_post("a", "2024-07-28"), None)])

        self.assertIn('<article class="article line-walks" data-pagefind-body>', html)
        self.assertIn('<p class="byline" data-pagefind-ignore>', html)
        self.assertIn('<ul class="tags" aria-label="נושאים" data-pagefind-ignore>', html)
        for part in ("facts", "places-box", "related"):
            self.assertRegex(html, rf'class="[^"]*{part}[^"]*"[^>]* data-pagefind-ignore')
        self.assertIn('<aside class="author-box" data-pagefind-ignore>', html)

    def test_search_skips_photos_and_their_alt_text(self) -> None:
        photo = Photo((Size("01-800.jpg", 800, 600),))

        self.assertIn('<div class="gallery" data-pagefind-ignore="all">', photo_gallery([photo]))

    def test_escapes_the_title(self) -> None:
        html = post_content(make_post("x", "2024-07-28", title="<script>"), SITE)

        self.assertIn("&lt;", html)
        self.assertNotIn("<script", html)

    def test_facts_box_has_the_facts_then_the_area(self) -> None:
        post = make_post(
            "a",
            "2024-07-28",
            facts=(Fact("משך", "2–5 שעות"), Fact("מתחילים", "S3 · Heerstraße")),
            area="גרונוולד",
        )

        html = post_content(post, SITE)

        self.assertIn('<h2 id="facts-title">בקצרה</h2>', html)
        self.assertIn('<dt>משך</dt><dd><bdi dir="ltr">2–5</bdi> שעות</dd>', html)
        self.assertIn('<dd><bdi dir="ltr">S3</bdi> · <bdi dir="ltr">Heerstraße</bdi></dd>', html)
        self.assertLess(html.index("מתחילים"), html.index("<dt>אזור</dt><dd>גרונוולד</dd>"))

    def test_a_number_range_in_a_fact_reads_left_to_right(self) -> None:
        post = make_post("a", "2024-07-28", facts=(Fact("משך", "2–5 שעות"),))

        self.assertIn('<dd><bdi dir="ltr">2–5</bdi> שעות</dd>', post_content(post, SITE))

    def test_no_facts_box_without_facts_or_area(self) -> None:
        self.assertNotIn("בקצרה", post_content(make_post("a", "2024-07-28"), SITE))

    def test_places_box_lists_places_and_links_to_the_map_without_tiles(self) -> None:
        post = make_post("a", "2024-07-28", places=(Place("Teufelsberg", 52.4977, 13.243),))

        html = post_content(post, SITE)

        self.assertIn('<li><bdi dir="ltr">Teufelsberg</bdi></li>', html)
        self.assertIn('href="../../map/?article=a"', html)
        for loaded in ("leaflet", "openstreetmap", "<script", 'id="map"'):
            self.assertNotIn(loaded, html.lower())

    def test_no_places_box_without_places(self) -> None:
        self.assertNotIn("places-box", post_content(make_post("a", "2024-07-28"), SITE))

    def test_author_box_has_the_first_name_a_line_and_the_about_link(self) -> None:
        html = post_content(make_post("a", "2024-07-28"), SITE)

        self.assertIn("<strong>אפרים</strong> שורה על המחבר.", html)
        self.assertIn('<a href="../../about/">עוד עליי</a>', html)


class StopsTest(unittest.TestCase):
    PARAGRAPHS = ("פתיחה", "## הר השטן", "טקסט א", "טקסט ב", "## רציף 17", "טקסט ג")

    def test_a_walks_headings_are_numbered_stops(self) -> None:
        post = make_post("a", "2024-07-28", kind="מסלול", paragraphs=self.PARAGRAPHS)

        html = post_content(post, SITE)

        self.assertIn('<ol class="stops">', html)
        self.assertEqual(html.count("<li>\n<h2>"), 2)
        self.assertIn("<li>\n<h2>הר השטן</h2>\n<p>טקסט א</p>\n<p>טקסט ב</p>\n</li>", html)
        self.assertLess(html.index("<p>פתיחה</p>"), html.index('<ol class="stops">'))

    def test_other_kinds_have_no_stops(self) -> None:
        for kind in ("מקום", "מדריך", "טיפ"):
            with self.subTest(kind=kind):
                post = make_post("a", "2024-07-28", kind=kind, paragraphs=self.PARAGRAPHS)

                html = post_content(post, SITE)

                self.assertNotIn("stops", html)
                self.assertIn("<h2>הר השטן</h2>", html)

    def test_a_walk_without_headings_has_no_list(self) -> None:
        post = make_post("a", "2024-07-28", kind="מסלול")

        self.assertNotIn("<ol", post_content(post, SITE))

    def test_the_article_carries_its_lines_class_for_the_colour(self) -> None:
        post = make_post("a", "2024-07-28", kind="מסלול", line="nature")

        self.assertIn('class="article line-nature"', post_content(post, SITE))


class RelatedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.me = make_post("me", "2024-07-20", line="walks", also=("jewish",), tags=("אגמים",))

    def slugs(self, *others: Post) -> list[str]:
        return [p.slug for p in related_posts(self.me, [self.me, *others])]

    def test_never_includes_the_article_itself(self) -> None:
        self.assertEqual(self.slugs(), [])

    def test_the_same_main_line_comes_first(self) -> None:
        shared_line = make_post("walk-old", "2020-01-01", line="walks")
        shared_also = make_post("jew-new", "2025-01-01", line="jewish")

        self.assertEqual(self.slugs(shared_also, shared_line), ["walk-old", "jew-new"])

    def test_then_shared_lines_then_shared_tags(self) -> None:
        by_line = make_post("by-line", "2020-01-01", line="jewish")
        by_tag = make_post("by-tag", "2025-01-01", line="art", tags=("אגמים",))
        both = make_post("both", "2021-01-01", line="art", also=("walks",), tags=("אגמים",))

        self.assertEqual(self.slugs(by_tag, by_line, both), ["both", "by-line", "by-tag"])

    def test_within_a_group_more_shared_tags_then_newer_then_slug(self) -> None:
        me = make_post("me", "2024-07-20", line="walks", tags=("אגמים", "טבע"))
        two = make_post("two", "2020-01-01", line="walks", tags=("אגמים", "טבע"))
        new = make_post("new", "2024-01-01", line="walks")
        old_b = make_post("old-b", "2019-01-01", line="walks")
        old_a = make_post("old-a", "2019-01-01", line="walks")

        ranked = related_posts(me, [old_b, new, me, old_a, two])

        self.assertEqual([p.slug for p in ranked], ["two", "new", "old-a"])

    def test_at_most_three(self) -> None:
        others = [make_post(f"p{i}", f"2024-01-0{i}", line="walks") for i in range(1, 6)]

        self.assertEqual(len(related_posts(self.me, others)), 3)

    def test_unrelated_articles_are_left_out(self) -> None:
        self.assertEqual(self.slugs(make_post("far", "2024-01-01", line="art")), [])

    def test_the_order_does_not_depend_on_the_input_order(self) -> None:
        others = [make_post(f"p{i}", f"2024-01-0{i}", line="walks") for i in range(1, 5)]

        self.assertEqual(
            related_posts(self.me, others), related_posts(self.me, list(reversed(others)))
        )

    def test_cards_link_to_the_article_and_show_line_title_and_cover(self) -> None:
        other = make_post("other", "2023-05-14", title="שלאכטנזה", line="nature")
        cover = Photo((Size("01-800.jpg", 800, 600),))

        html = post_content(self.me, SITE, related=[Related(other, cover)])

        self.assertIn(
            '<a href="../../nature/other/"><img src="../../nature/other/01-800.jpg"', html
        )
        self.assertIn("אגמים, יערות וטבע", html)
        self.assertIn('<span class="card-title">שלאכטנזה</span>', html)

    def test_no_related_section_when_there_are_none(self) -> None:
        self.assertNotIn("related", post_content(self.me, SITE))


class GalleryTest(unittest.TestCase):
    def photos(self, n: int) -> list[Photo]:
        return [
            Photo((Size(f"{i:02}-800.jpg", 800, 600), Size(f"{i:02}-1600.jpg", 1600, 1200)))
            for i in range(1, n + 1)
        ]

    def test_the_cover_comes_first_then_two_more(self) -> None:
        html = photo_gallery(self.photos(5), cover=2)

        grid = html.split("</ul>")[0]
        self.assertLess(grid.index("03-800.jpg"), grid.index("01-800.jpg"))
        self.assertEqual(grid.count("<li>"), 3)
        self.assertNotIn("04-800.jpg", grid)

    def test_the_rest_open_under_all_n_photos(self) -> None:
        html = photo_gallery(self.photos(9))

        self.assertIn("<summary>כל 9 התמונות</summary>", html)
        self.assertIn('alt="תמונה 4 מתוך 9"', html)
        self.assertIn('<a href="09-1600.jpg">', html)

    def test_three_or_fewer_photos_have_no_all_photos_control(self) -> None:
        for n in (1, 2, 3):
            self.assertNotIn("summary", photo_gallery(self.photos(n)))

    def test_only_the_cover_loads_at_once(self) -> None:
        html = photo_gallery(self.photos(5))

        self.assertEqual(html.count("loading="), 4)
        self.assertNotIn("loading=", html.split("</li>")[0])

    def test_cover_photo_uses_the_named_file_else_the_first(self) -> None:
        paths = (Path("01.jpg"), Path("02.jpg"))
        photos = self.photos(2)

        self.assertIs(cover_photo(make_post("a", "2024-07-28", photos=paths), photos), photos[0])
        self.assertIs(
            cover_photo(make_post("a", "2024-07-28", photos=paths, cover="02.jpg"), photos),
            photos[1],
        )
        self.assertIsNone(cover_photo(make_post("a", "2024-07-28"), []))


class HeadingRenderTest(unittest.TestCase):
    def test_a_heading_paragraph_becomes_an_h2_and_the_rest_stays_a_paragraph(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("פתיחה", "## הר השטן", "טקסט"))

        html = post_content(post, SITE)

        self.assertIn("<p>פתיחה</p>\n<h2>הר השטן</h2>\n<p>טקסט</p>", html)
        self.assertNotIn("##", html)

    def test_a_heading_is_escaped_and_isolates_latin_runs(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("## Teufelsberg & <b>",))

        html = post_content(post, SITE)

        self.assertIn(
            '<h2><bdi dir="ltr">Teufelsberg</bdi> &amp; &lt;<bdi dir="ltr">b</bdi>&gt;</h2>', html
        )

    def test_a_hash_inside_a_paragraph_stays_text(self) -> None:
        post = make_post("a", "2024-07-28", paragraphs=("זה # לא כותרת",))

        self.assertIn("<p>זה # לא כותרת</p>", post_content(post, SITE))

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
        self.assertIn('sizes="(min-width: 40rem) 25vw, 100vw"', html)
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
        self.assertNotIn("gallery", post_content(make_post("a", "2024-07-28"), SITE))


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
        self.html = map_content(SITE, [self.old, self.new, make_post("none", "2024-07-29")])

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
                ("Admiralbrücke", "../walks/new/", "חדש"),
                ("</script>", "../walks/new/", "חדש"),
                ("Tempelhofer Feld", "../walks/old/", "ישן"),
            ],
        )
        self.assertEqual(self.places()[2]["lat"], 52.473)

    def test_a_place_name_cannot_end_the_data_script(self) -> None:
        self.assertEqual(self.html.count("</script>"), 3)

    def test_list_works_without_javascript_newest_post_first(self) -> None:
        self.assertIn("3 מקומות מ-2 פוסטים", self.html)
        self.assertLess(
            self.html.index('<li><a href="../walks/new/">'),
            self.html.index('<li><a href="../walks/old/">'),
        )
        self.assertIn('<ul><li><bdi dir="ltr">Tempelhofer Feld</bdi></li></ul>', self.html)
        self.assertNotIn("walks/none/", self.html)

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

    def test_home_lines_articles_and_redirects(self) -> None:
        self.assertEqual(
            sorted(self.pages),
            [
                "2023/index.html",
                "2023/old/index.html",
                "2024/a/index.html",
                "2024/b/index.html",
                "2024/index.html",
                "art/index.html",
                "index.html",
                "jewish/index.html",
                "nature/index.html",
                "start/index.html",
                "tags/index.html",
                "tags/neighbourhoods/index.html",
                "tags/parks/index.html",
                "walks/a/index.html",
                "walks/b/index.html",
                "walks/index.html",
                "walks/old/index.html",
            ],
        )

    def test_depths_match_paths(self) -> None:
        for path, page in self.pages.items():
            self.assertEqual(page.depth, path.count("/"), path)

    def test_articles_are_at_their_line_and_slug(self) -> None:
        self.assertEqual(post_url(self.posts[0]), "walks/old/")
        self.assertEqual(self.pages["walks/old/index.html"].title, "ישן")

    def test_home_lists_the_latest_posts_and_no_trips(self) -> None:
        home = self.pages["index.html"].content

        self.assertLess(home.index('href="walks/b/"'), home.index('href="walks/a/"'))
        self.assertNotIn("הנסיעות", home)
        self.assertNotIn('href="2024/"', home)

    def test_old_addresses_are_redirect_pages(self) -> None:
        for path, target in (
            ("2024/index.html", ""),
            ("2023/index.html", ""),
            ("2024/a/index.html", "walks/a/"),
            ("2023/old/index.html", "walks/old/"),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.pages[path].redirect_to, target)
        self.assertEqual(
            sum(page.redirect_to is not None for page in self.pages.values()), 5, "and no others"
        )

    def test_the_sitemap_leaves_out_redirect_pages(self) -> None:
        sitemap = sitemap_xml(SITE, list(self.pages.values()))

        self.assertIn("<loc>https://example.org/berlin/walks/a/</loc>", sitemap)
        self.assertIn("<loc>https://example.org/berlin/jewish/</loc>", sitemap)
        self.assertNotIn("/berlin/2024/", sitemap)
        self.assertNotIn("/berlin/2023/", sitemap)

    def test_a_year_is_a_post_s_trip_not_its_date(self) -> None:
        pages = redirect_pages([make_post("late", "2025-01-03", trip="2024")])

        self.assertEqual([p.path for p in pages], ["2024/index.html", "2024/late/index.html"])

    def test_posts_have_no_previous_or_next_links(self) -> None:
        for path in ("walks/old/index.html", "walks/a/index.html", "walks/b/index.html"):
            self.assertNotIn("post-nav", self.pages[path].content)

    def test_posts_use_the_wide_frame_and_the_lead_as_description(self) -> None:
        page = self.pages["walks/a/index.html"]

        self.assertTrue(page.wide)
        self.assertEqual(page.description, "פתיח.")
        self.assertFalse(self.pages["index.html"].wide)

    def test_tag_page_lists_its_posts_newest_first_across_trips(self) -> None:
        page = self.pages["tags/parks/index.html"]
        parks = page.content

        self.assertEqual(page.title, "פארקים")
        self.assertIn("<h1>פארקים</h1>", parks)
        self.assertIn("2 פוסטים", parks)
        self.assertLess(
            parks.index('href="../../walks/a/"'), parks.index('href="../../walks/old/"')
        )
        self.assertNotIn("walks/b/", parks)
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
        home, *others = site_pages(SITE, [])

        self.assertEqual([p.path for p in others], [f"{key}/index.html" for key in SITE.lines])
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

    def test_preview_image_is_the_cover_and_the_description_the_lead(self) -> None:
        first = Photo((Size("01-800.jpg", 800, 600), Size("01-1600.jpg", 1600, 1200)))
        second = Photo((Size("02-800.jpg", 800, 600), Size("02-1600.jpg", 1600, 1200)))
        post = make_post("c", "2024-07-30", photos=(Path("01.jpg"), Path("02.jpg")), cover="02.jpg")

        (page,) = (
            p
            for p in site_pages(SITE, [post], {("2024", "c"): (first, second)})
            if p.path == "walks/c/index.html"
        )

        self.assertEqual(page.image, Size("walks/c/02-1600.jpg", 1600, 1200))
        self.assertEqual(page.description, post.lead)

    def test_post_with_a_photo(self) -> None:
        html = self.html("walks/a/index.html")

        self.assertIn('<meta name="description" content="פתיח.">', html)
        self.assertIn('<meta property="og:type" content="article">', html)
        self.assertIn('<meta property="og:title" content="עם &amp; תמונה">', html)
        self.assertIn(
            '<meta property="og:url" content="https://example.org/berlin/walks/a/">', html
        )
        self.assertIn('<link rel="canonical" href="https://example.org/berlin/walks/a/">', html)
        self.assertIn('<meta property="og:locale" content="he_IL">', html)
        self.assertIn(
            '<meta property="og:image" content="https://example.org/berlin/walks/a/01-1600.jpg">',
            html,
        )
        self.assertIn('<meta property="og:image:width" content="1600">', html)
        self.assertIn('href="../../feed.xml"', html)

    def test_post_without_photos_has_no_image(self) -> None:
        html = self.html("walks/b/index.html")

        self.assertNotIn("og:image", html)
        self.assertNotIn("twitter:card", html)

    def test_a_redirect_page_has_a_canonical_link_to_its_target_and_noindex(self) -> None:
        html = self.html("2024/a/index.html")

        self.assertIn('<link rel="canonical" href="https://example.org/berlin/walks/a/">', html)
        self.assertIn('<meta name="robots" content="noindex">', html)
        self.assertIn('<meta http-equiv="refresh" content="0; url=../../walks/a/">', html)
        self.assertNotIn("og:", html)

    def test_every_page_has_a_description_and_its_own_address(self) -> None:
        for path, page in self.pages.items():
            if page.redirect_to is not None:
                continue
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
        self.assertEqual(items[1].findtext("link"), "https://example.org/berlin/walks/old/")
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
                "https://example.org/berlin/walks/a/",
                "https://example.org/berlin/start/",
                "https://example.org/berlin/jewish/",
                "https://example.org/berlin/nature/",
                "https://example.org/berlin/art/",
                "https://example.org/berlin/walks/",
            ],
        )


if __name__ == "__main__":
    unittest.main()
