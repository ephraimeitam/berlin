import datetime
import tempfile
import unittest
from pathlib import Path

from berlin.content import (
    Place,
    PostError,
    internal_links,
    parse_post,
    read_post,
    read_posts,
)

PATH = Path("posts/2023-05-14-tempelhof/post.txt")

VALID = """\
title: שדה התעופה טמפלהוף ביום ראשון
date: 2023-05-14
trip: 2023
tags: parks, neighbourhoods
places: Tempelhofer Feld | 52.4730, 13.4039
places: Schillerkiez | 52.4775, 13.4235
---
פסקה ראשונה.
עם שורה שנייה.

פסקה שנייה, עם קישור https://www.thf-berlin.de/
"""


def parse(text: str) -> object:
    return parse_post(text, PATH, slug="tempelhof")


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
        post = parse_post("title: א\ndate: 2024-07-28\ntrip: 2024\n---\nטקסט\n", PATH, slug="a")

        self.assertEqual(post.tags, ())
        self.assertEqual(post.places, ())

    def test_ignores_a_byte_order_mark_and_windows_line_endings(self) -> None:
        text = "﻿title: א\r\ndate: 2024-07-28\r\ntrip: 2024\r\n---\r\nאחת\r\n\r\nשתיים\r\n"

        post = parse_post(text, PATH, slug="a")

        self.assertEqual(post.title, "א")
        self.assertEqual(post.paragraphs, ("אחת", "שתיים"))

    def test_keeps_a_colon_inside_a_value(self) -> None:
        post = parse_post(
            "title: ברלין: יום ראשון\ndate: 2024-07-28\ntrip: 2024\n---\nט\n", PATH, "a"
        )

        self.assertEqual(post.title, "ברלין: יום ראשון")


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
        self.assert_error("date: 2023-05-14\ntrip: 2023\n---\nט\n", "'title' is required", None)

    def test_empty_title(self) -> None:
        self.assert_error(
            "title:\ndate: 2023-05-14\ntrip: 2023\n---\nט\n", "'title' is required", 1
        )

    def test_missing_date(self) -> None:
        self.assert_error("title: א\ntrip: 2023\n---\nט\n", "'date' is required", None)

    def test_missing_trip(self) -> None:
        self.assert_error("title: א\ndate: 2023-05-14\n---\nט\n", "'trip' is required", None)

    def test_invalid_date(self) -> None:
        self.assert_error(
            "title: א\ndate: 14/05/2023\ntrip: 2023\n---\nט\n", "date must be yyyy-mm-dd", 2
        )

    def test_impossible_date(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-02-30\ntrip: 2023\n---\nט\n", "date must be yyyy-mm-dd", 2
        )

    def test_trip_not_a_year(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-05-14\ntrip: summer\n---\nט\n", "trip must be a year", 3
        )

    def test_malformed_place(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-05-14\ntrip: 2023\nplaces: Tempelhofer Feld\n---\nט\n",
            "places must be 'name | lat, lon'",
            4,
        )

    def test_place_out_of_range(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-05-14\ntrip: 2023\nplaces: X | 152.4, 13.4\n---\nט\n",
            "coordinates out of range",
            4,
        )

    def test_missing_separator(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-05-14\ntrip: 2023\nט\n", "expected 'key: value' or '---'", 4
        )

    def test_missing_separator_at_end_of_header(self) -> None:
        self.assert_error("title: א\ndate: 2023-05-14\ntrip: 2023\n", "no '---' line", 3)

    def test_unknown_key(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-05-14\ntrip: 2023\nauthor: me\n---\nט\n",
            "unknown key 'author'",
            4,
        )

    def test_repeated_key(self) -> None:
        self.assert_error(
            "title: א\ntitle: ב\ndate: 2023-05-14\ntrip: 2023\n---\nט\n",
            "'title' appears more than once",
            2,
        )

    def test_unknown_tag(self) -> None:
        with self.assertRaises(PostError) as caught:
            parse_post(VALID, PATH, slug="tempelhof", known_tags={"parks"})
        self.assertIn("unknown tag 'neighbourhoods'", caught.exception.message)
        self.assertIn("src/berlin/site.py", caught.exception.message)
        self.assertEqual(caught.exception.line, 4)

    def test_known_tags(self) -> None:
        post = parse_post(VALID, PATH, slug="tempelhof", known_tags={"parks", "neighbourhoods"})

        self.assertEqual(post.tags, ("parks", "neighbourhoods"))

    def test_bad_link_target(self) -> None:
        self.assert_error(
            "title: א\ndate: 2023-05-14\ntrip: 2023\n---\nשורה\nראו [כאן](www.example.de)\n",
            "link target must be a web address, mailto: or <trip>/<slug>",
            6,
        )

    def test_good_link_targets(self) -> None:
        text = (
            "title: א\ndate: 2023-05-14\ntrip: 2023\n---\n"
            "[אתר](https://a.de/) [מייל](mailto:a@b.de) [פוסט](2024/haus-der-liebe)\n"
        )

        post = parse_post(text, PATH, slug="a")

        self.assertEqual(len(post.paragraphs), 1)

    def test_empty_text(self) -> None:
        self.assert_error("title: א\ndate: 2023-05-14\ntrip: 2023\n---\n\n", "has no text", 5)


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
            "title: ב\ndate: 2024-07-28\ntrip: 2024\n---\nראו [טמפלהוף](2023/tempelhof).\n",
        )

        posts = read_posts(self.root)

        self.assertEqual(internal_links(posts[1]), [("2023", "tempelhof")])

    def test_read_posts_rejects_a_link_to_a_missing_post(self) -> None:
        self.make(
            "2024-07-28-later",
            "title: ב\ndate: 2024-07-28\ntrip: 2024\n---\nראו [טמפלהוף](2023/tempelhof).\n",
        )

        with self.assertRaises(PostError) as caught:
            read_posts(self.root)
        self.assertIn(
            "link to a post that does not exist: 2023/tempelhof", caught.exception.message
        )

    def test_read_posts_checks_tags_when_given_the_known_ones(self) -> None:
        self.make("2023-05-14-tempelhof")

        self.assertEqual(len(read_posts(self.root)), 1)
        with self.assertRaises(PostError) as caught:
            read_posts(self.root, known_tags={"parks"})
        self.assertEqual(caught.exception.line, 4)

    def test_read_posts_rejects_a_repeated_slug_in_one_trip(self) -> None:
        self.make("2023-05-14-tempelhof")
        self.make("2023-05-15-tempelhof", VALID.replace("2023-05-14", "2023-05-15"))

        with self.assertRaises(PostError) as caught:
            read_posts(self.root)
        self.assertIn("already has a post with the slug 'tempelhof'", caught.exception.message)


if __name__ == "__main__":
    unittest.main()
