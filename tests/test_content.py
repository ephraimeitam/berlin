import datetime
import tempfile
import unittest
from pathlib import Path

from berlin.content import (
    Fact,
    Place,
    Post,
    PostError,
    internal_links,
    is_heading,
    parse_post,
    read_post,
    read_posts,
)

PATH = Path("posts/2023-05-14-tempelhof/post.txt")

VALID = """\
title: שדה התעופה טמפלהוף ביום ראשון
date: 2023-05-14
trip: 2023
line: walks
kind: מקום
lead: פתיח.
checked: 2024-07
tags: parks, neighbourhoods
places: Tempelhofer Feld | 52.4730, 13.4039
places: Schillerkiez | 52.4775, 13.4235
---
פסקה ראשונה.
עם שורה שנייה.

פסקה שנייה, עם קישור https://www.thf-berlin.de/
"""


LINES = {"start", "jewish", "nature", "art", "walks"}
KINDS = {"מקום", "מסלול", "מדריך", "טיפ"}
BASE = "title: א\ndate: 2024-07-28\ntrip: 2024\n"
# The four guide fields every post must have (#40), after title, date and trip.
REQUIRED = {"line": "walks", "kind": "מקום", "lead": "פתיח.", "checked": "2024-07"}
GUIDE = "".join(f"{key}: {value}\n" for key, value in REQUIRED.items())
GUIDE_CRLF = GUIDE.replace("\n", "\r\n")


def parse(text: str) -> Post:
    return parse_post(text, PATH, slug="tempelhof")


def parse_guide(header: str, body: str = "טקסט\n", photos: tuple[Path, ...] = ()) -> Post:
    """Parse a post with ``header`` after title, date and trip, checking lines and kinds.

    Required guide fields that ``header`` leaves out are added after it.
    """
    given = {line.partition(":")[0] for line in header.splitlines()}
    rest = "".join(f"{k}: {v}\n" for k, v in REQUIRED.items() if k not in given)
    return parse_post(
        f"{BASE}{header}{rest}---\n{body}",
        PATH,
        slug="tempelhof",
        photos=photos,
        known_lines=LINES,
        known_kinds=KINDS,
    )


class ParsePostTest(unittest.TestCase):
    def test_reads_every_field(self) -> None:
        post = parse_post(VALID, PATH, slug="tempelhof")

        self.assertEqual(post.slug, "tempelhof")
        self.assertEqual(post.title, "שדה התעופה טמפלהוף ביום ראשון")
        self.assertEqual(post.date, datetime.date(2023, 5, 14))
        self.assertEqual(post.trip, "2023")
        self.assertEqual(post.tags, ("parks", "neighbourhoods"))
        self.assertEqual(
            post.places,
            (
                Place("Tempelhofer Feld", 52.4730, 13.4039),
                Place("Schillerkiez", 52.4775, 13.4235),
            ),
        )
        self.assertEqual(
            post.paragraphs,
            ("פסקה ראשונה.\nעם שורה שנייה.", "פסקה שנייה, עם קישור https://www.thf-berlin.de/"),
        )

    def test_tags_and_places_are_optional(self) -> None:
        post = parse_post(
            f"title: א\ndate: 2024-07-28\ntrip: 2024\n{GUIDE}---\nטקסט\n", PATH, slug="a"
        )

        self.assertEqual(post.tags, ())
        self.assertEqual(post.places, ())

    def test_ignores_a_byte_order_mark_and_windows_line_endings(self) -> None:
        text = (
            f"﻿title: א\r\ndate: 2024-07-28\r\ntrip: 2024\r\n{GUIDE_CRLF}---\r\nאחת\r\n\r\nשתיים\r\n"
        )

        post = parse_post(text, PATH, slug="a")

        self.assertEqual(post.title, "א")
        self.assertEqual(post.paragraphs, ("אחת", "שתיים"))

    def test_keeps_a_colon_inside_a_value(self) -> None:
        post = parse_post(
            f"title: ברלין: יום ראשון\ndate: 2024-07-28\ntrip: 2024\n{GUIDE}---\nט\n", PATH, "a"
        )

        self.assertEqual(post.title, "ברלין: יום ראשון")


GUIDE_HEADER = """\
line: walks
also: jewish, nature
kind: מסלול
area: גרונוולד
lead: תל שנבנה מהריסות העיר.
fact: משך | 2–5 שעות
fact: מתחילים | S3 · Heerstraße
checked: 2026-07
cover: 02.jpg
"""


class GuideFieldsTest(unittest.TestCase):
    def test_reads_every_new_field(self) -> None:
        photos = (Path("01.jpg"), Path("02.jpg"))

        post = parse_guide(GUIDE_HEADER, photos=photos)

        self.assertEqual(post.line, "walks")
        self.assertEqual(post.also, ("jewish", "nature"))
        self.assertEqual(post.kind, "מסלול")
        self.assertEqual(post.area, "גרונוולד")
        self.assertEqual(post.lead, "תל שנבנה מהריסות העיר.")
        self.assertEqual(post.facts, (Fact("משך", "2–5 שעות"), Fact("מתחילים", "S3 · Heerstraße")))
        self.assertEqual(post.checked, "2026-07")
        self.assertEqual(post.cover, "02.jpg")

    def test_also_area_fact_and_cover_are_optional(self) -> None:
        post = parse_guide("")

        self.assertEqual(post.also, ())
        self.assertIsNone(post.area)
        self.assertEqual(post.facts, ())
        self.assertIsNone(post.cover)

    def test_lines_and_kinds_are_not_checked_without_the_known_ones(self) -> None:
        post = parse(f"{BASE}line: anything\nkind: whatever\nlead: א\nchecked: 2024-07\n---\nט\n")

        self.assertEqual((post.line, post.kind), ("anything", "whatever"))

    def test_also_is_a_comma_list_and_may_have_one_line(self) -> None:
        post = parse_guide("line: walks\nalso: art\n")

        self.assertEqual(post.also, ("art",))

    def test_fact_value_may_contain_a_bar(self) -> None:
        post = parse_guide("fact: כניסה | חינם | ביום ראשון\n")

        self.assertEqual(post.facts, (Fact("כניסה", "חינם | ביום ראשון"),))

    def test_every_kind_and_line_is_accepted(self) -> None:
        for line in LINES:
            for kind in KINDS:
                with self.subTest(line=line, kind=kind):
                    post = parse_guide(f"line: {line}\nkind: {kind}\n")
                    self.assertEqual((post.line, post.kind), (line, kind))

    def test_checked_months(self) -> None:
        for month in ("2026-01", "2026-12"):
            with self.subTest(month=month):
                self.assertEqual(parse_guide(f"checked: {month}\n").checked, month)


class GuideFieldErrorTest(unittest.TestCase):
    def assert_error(self, header: str, message: str, line: int) -> None:
        with self.assertRaises(PostError) as caught:
            parse_guide(header, photos=(Path("01.jpg"),))
        self.assertIn(message, caught.exception.message)
        self.assertEqual(caught.exception.line, line)
        self.assertEqual(caught.exception.path, PATH)

    def test_unknown_line(self) -> None:
        self.assert_error("line: food\n", "unknown line 'food'", 4)

    def test_unknown_line_in_also(self) -> None:
        self.assert_error("line: walks\nalso: art, food\n", "unknown line 'food'", 5)

    def test_also_repeating_the_main_line(self) -> None:
        self.assert_error("line: walks\nalso: art, walks\n", "repeats the main line 'walks'", 5)

    def test_also_listing_a_line_twice(self) -> None:
        self.assert_error("line: walks\nalso: art, art\n", "more than once", 5)

    def test_unknown_kind(self) -> None:
        self.assert_error("kind: מסעדה\n", "unknown kind 'מסעדה'", 4)

    def test_fact_without_a_value(self) -> None:
        self.assert_error("fact: משך |\n", "fact must be 'label | value'", 4)

    def test_fact_without_a_label(self) -> None:
        self.assert_error("fact: | 2 שעות\n", "fact must be 'label | value'", 4)

    def test_fact_without_a_bar(self) -> None:
        self.assert_error("fact: משך 2 שעות\n", "fact must be 'label | value'", 4)

    def test_malformed_checked(self) -> None:
        for value in ("2026", "2026-13", "2026-00", "2026-7", "2026-07-18", "יולי 2026"):
            with self.subTest(value=value):
                self.assert_error(f"checked: {value}\n", "checked must be a year and month", 4)

    def test_cover_not_in_the_folder(self) -> None:
        self.assert_error("cover: 09.jpg\n", "cover '09.jpg' is not a photo", 4)

    def test_cover_in_a_post_without_photos(self) -> None:
        with self.assertRaises(PostError) as caught:
            parse_guide("cover: 01.jpg\n")
        self.assertIn("is not a photo", caught.exception.message)

    def test_empty_values(self) -> None:
        for key in ("also", "area", "cover"):
            with self.subTest(key=key):
                self.assert_error(f"{key}:\n", f"'{key}' is empty", 4)

    def test_empty_required_values(self) -> None:
        for key in REQUIRED:
            with self.subTest(key=key):
                self.assert_error(f"{key}:\n", f"'{key}' is required", 4)

    def test_missing_required_guide_fields(self) -> None:
        for key in REQUIRED:
            with self.subTest(key=key):
                header = "".join(f"{k}: {v}\n" for k, v in REQUIRED.items() if k != key)
                with self.assertRaises(PostError) as caught:
                    parse(f"{BASE}{header}---\nט\n")
                self.assertIn(f"'{key}' is required", caught.exception.message)
                self.assertIsNone(caught.exception.line)

    def test_a_repeated_single_field(self) -> None:
        self.assert_error("lead: א\nlead: ב\n", "'lead' appears more than once", 5)


class HeadingTest(unittest.TestCase):
    def test_a_line_starting_with_two_hashes_is_a_paragraph_of_its_own(self) -> None:
        post = parse_guide("", "פתיחה\n\n## הר השטן\nטקסט תחת הכותרת\n")

        self.assertEqual(post.paragraphs, ("פתיחה", "## הר השטן", "טקסט תחת הכותרת"))
        self.assertEqual([is_heading(p) for p in post.paragraphs], [False, True, False])

    def test_a_heading_in_the_middle_of_a_paragraph_splits_it(self) -> None:
        post = parse_guide("", "אחת\nשתיים\n## כותרת\nשלוש\n")

        self.assertEqual(post.paragraphs, ("אחת\nשתיים", "## כותרת", "שלוש"))

    def test_consecutive_headings(self) -> None:
        post = parse_guide("", "## א\n## ב\nטקסט\n")

        self.assertEqual(post.paragraphs, ("## א", "## ב", "טקסט"))

    def test_nothing_else_changes(self) -> None:
        post = parse_guide("", "אחת\nשתיים\n\nשלוש # לא כותרת\n#חשבון\n##צמוד\n")

        self.assertEqual(post.paragraphs, ("אחת\nשתיים", "שלוש # לא כותרת\n#חשבון\n##צמוד"))
        self.assertFalse(any(is_heading(p) for p in post.paragraphs))

    def test_a_post_with_only_a_heading_has_text(self) -> None:
        self.assertEqual(parse_guide("", "## כותרת\n").paragraphs, ("## כותרת",))


class ParsePostErrorTest(unittest.TestCase):
    def assert_error(self, text: str, message: str, line: int | None) -> None:
        with self.assertRaises(PostError) as caught:
            parse(text)
        self.assertIn(message, caught.exception.message)
        self.assertEqual(caught.exception.line, line)
        self.assertEqual(caught.exception.path, PATH)
        expected_where = f"{PATH}:{line}" if line is not None else str(PATH)
        self.assertTrue(str(caught.exception).startswith(expected_where))

    def test_missing_title(self) -> None:
        self.assert_error(
            f"date: 2023-05-14\ntrip: 2023\n{GUIDE}---\nט\n", "'title' is required", None
        )

    def test_empty_title(self) -> None:
        self.assert_error(
            f"title:\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}---\nט\n", "'title' is required", 1
        )

    def test_missing_date(self) -> None:
        self.assert_error(f"title: א\ntrip: 2023\n{GUIDE}---\nט\n", "'date' is required", None)

    def test_missing_trip(self) -> None:
        self.assert_error("title: א\ndate: 2023-05-14\n---\nט\n", "'trip' is required", None)

    def test_invalid_date(self) -> None:
        self.assert_error(
            f"title: א\ndate: 14/05/2023\ntrip: 2023\n{GUIDE}---\nט\n", "date must be yyyy-mm-dd", 2
        )

    def test_impossible_date(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-02-30\ntrip: 2023\n{GUIDE}---\nט\n", "date must be yyyy-mm-dd", 2
        )

    def test_trip_not_a_year(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: summer\n{GUIDE}---\nט\n", "trip must be a year", 3
        )

    def test_malformed_place(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}places: Tempelhofer Feld\n---\nט\n",
            "places must be 'name | lat, lon'",
            8,
        )

    def test_place_out_of_range(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}places: X | 152.4, 13.4\n---\nט\n",
            "coordinates out of range",
            8,
        )

    def test_missing_separator(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}ט\n",
            "expected 'key: value' or '---'",
            8,
        )

    def test_missing_separator_at_end_of_header(self) -> None:
        self.assert_error(f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}", "no '---' line", 7)

    def test_unknown_key(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}author: me\n---\nט\n",
            "unknown key 'author'",
            8,
        )

    def test_repeated_key(self) -> None:
        self.assert_error(
            f"title: א\ntitle: ב\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}---\nט\n",
            "'title' appears more than once",
            2,
        )

    def test_unknown_tag(self) -> None:
        with self.assertRaises(PostError) as caught:
            parse_post(VALID, PATH, slug="tempelhof", known_tags={"parks"})
        self.assertIn("unknown tag 'neighbourhoods'", caught.exception.message)
        self.assertIn("src/berlin/site.py", caught.exception.message)
        self.assertEqual(caught.exception.line, 8)

    def test_known_tags(self) -> None:
        post = parse_post(VALID, PATH, slug="tempelhof", known_tags={"parks", "neighbourhoods"})

        self.assertEqual(post.tags, ("parks", "neighbourhoods"))

    def test_bad_link_target(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}---\n"
            "שורה\nראו [כאן](www.example.de)\n",
            "link target must be a web address, mailto: or a post's slug",
            10,
        )

    def test_the_old_trip_and_slug_target_is_no_longer_accepted(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}---\n"
            "שורה\nראו [כאן](2024/haus-der-liebe)\n",
            "link target must be a web address, mailto: or a post's slug",
            10,
        )

    def test_good_link_targets(self) -> None:
        text = (
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}---\n"
            "[אתר](https://a.de/) [מייל](mailto:a@b.de) [פוסט](haus-der-liebe)\n"
        )

        post = parse_post(text, PATH, slug="a")

        self.assertEqual(len(post.paragraphs), 1)

    def test_empty_text(self) -> None:
        self.assert_error(
            f"title: א\ndate: 2023-05-14\ntrip: 2023\n{GUIDE}---\n\n", "has no text", 9
        )


class ReadFolderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def make(self, name: str, text: str = VALID, files: tuple[str, ...] = ()) -> Path:
        folder = self.root / name
        folder.mkdir()
        (folder / "post.txt").write_text(text, encoding="utf-8")
        for file in files:
            (folder / file).write_bytes(b"")
        return folder

    def test_slug_comes_from_the_folder_name(self) -> None:
        post = read_post(self.make("2023-05-14-tempelhof"))

        self.assertEqual(post.slug, "tempelhof")

    def test_photos_are_images_in_file_name_order(self) -> None:
        folder = self.make(
            "2023-05-14-tempelhof", files=("02.jpg", "10.JPG", "01.jpeg", "notes.md", "03.png")
        )

        post = read_post(folder)

        self.assertEqual([p.name for p in post.photos], ["01.jpeg", "02.jpg", "03.png", "10.JPG"])

    def test_folder_name_without_a_date(self) -> None:
        folder = self.make("tempelhof")

        with self.assertRaises(PostError) as caught:
            read_post(folder)
        self.assertIn("folder name must be <yyyy-mm-dd>-<slug>", caught.exception.message)

    def test_folder_name_with_an_upper_case_slug(self) -> None:
        folder = self.make("2023-05-14-Tempelhof")

        with self.assertRaises(PostError):
            read_post(folder)

    def test_folder_without_post_txt(self) -> None:
        folder = self.root / "2023-05-14-tempelhof"
        folder.mkdir()

        with self.assertRaises(PostError) as caught:
            read_post(folder)
        self.assertEqual(caught.exception.message, "missing")
        self.assertEqual(caught.exception.path, folder / "post.txt")

    def test_post_txt_not_utf8(self) -> None:
        folder = self.root / "2023-05-14-tempelhof"
        folder.mkdir()
        (folder / "post.txt").write_bytes("title: א".encode("cp1255"))

        with self.assertRaises(PostError) as caught:
            read_post(folder)
        self.assertIn("not UTF-8", caught.exception.message)

    def test_read_posts_sorts_by_date_and_skips_hidden_folders(self) -> None:
        later = VALID.replace("2023-05-14", "2023-05-20")
        self.make("2023-05-20-later", later)
        self.make("2023-05-14-tempelhof")
        (self.root / ".hidden").mkdir()
        (self.root / "README.md").write_text("", encoding="utf-8")

        posts = read_posts(self.root)

        self.assertEqual([p.slug for p in posts], ["tempelhof", "later"])

    def test_read_posts_accepts_a_link_to_another_post(self) -> None:
        self.make("2023-05-14-tempelhof")
        self.make(
            "2024-07-28-later",
            f"title: ב\ndate: 2024-07-28\ntrip: 2024\n{GUIDE}---\nראו [טמפלהוף](tempelhof).\n",
        )

        posts = read_posts(self.root)

        self.assertEqual(internal_links(posts[1]), ["tempelhof"])

    def test_read_posts_rejects_a_link_to_a_missing_post(self) -> None:
        self.make(
            "2024-07-28-later",
            f"title: ב\ndate: 2024-07-28\ntrip: 2024\n{GUIDE}---\nראו [טמפלהוף](tempelhof).\n",
        )

        with self.assertRaises(PostError) as caught:
            read_posts(self.root)
        self.assertIn("link to a post that does not exist: tempelhof", caught.exception.message)

    def test_read_posts_checks_tags_when_given_the_known_ones(self) -> None:
        self.make("2023-05-14-tempelhof")

        self.assertEqual(len(read_posts(self.root)), 1)
        with self.assertRaises(PostError) as caught:
            read_posts(self.root, known_tags={"parks"})
        self.assertEqual(caught.exception.line, 8)

    def test_read_posts_rejects_a_repeated_slug_in_one_trip(self) -> None:
        self.make("2023-05-14-tempelhof")
        self.make("2023-05-15-tempelhof", VALID.replace("2023-05-14", "2023-05-15"))

        with self.assertRaises(PostError) as caught:
            read_posts(self.root)
        self.assertIn("slug 'tempelhof' is already used", caught.exception.message)
        self.assertEqual(caught.exception.path, self.root / "2023-05-15-tempelhof" / "post.txt")

    def test_read_posts_rejects_a_repeated_slug_across_trips(self) -> None:
        self.make("2023-05-14-tempelhof")
        self.make("2024-05-14-tempelhof", VALID.replace("2023", "2024"))

        with self.assertRaises(PostError) as caught:
            read_posts(self.root)
        self.assertIn("slug 'tempelhof' is already used", caught.exception.message)

    def test_read_posts_checks_lines_and_kinds_when_given_the_known_ones(self) -> None:
        text = VALID.replace("line: walks", "line: food")
        self.make("2023-05-14-tempelhof", text)

        self.assertEqual(read_posts(self.root)[0].line, "food")
        with self.assertRaises(PostError) as caught:
            read_posts(self.root, known_lines=LINES)
        self.assertIn("unknown line 'food'", caught.exception.message)
        with self.assertRaises(PostError) as caught:
            read_posts(self.root, known_kinds={"טיפ"})
        self.assertIn("unknown kind 'מקום'", caught.exception.message)

    def test_cover_is_checked_against_the_photos_in_the_folder(self) -> None:
        text = VALID.replace("---\n", "cover: 02.jpg\n---\n", 1)
        self.make("2023-05-14-tempelhof", text, files=("01.jpg", "02.jpg"))
        self.assertEqual(read_posts(self.root)[0].cover, "02.jpg")

        other = self.make("2023-05-15-other", text.replace("2023-05-14", "2023-05-15"))
        with self.assertRaises(PostError) as caught:
            read_post(other)
        self.assertIn("cover '02.jpg' is not a photo", caught.exception.message)


if __name__ == "__main__":
    unittest.main()
