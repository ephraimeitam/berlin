import re
import unittest

from berlin.site import SITE

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EMAIL_ADDRESS = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$")


class SiteTest(unittest.TestCase):
    def test_url_is_the_full_address_ending_in_a_slash(self) -> None:
        self.assertRegex(SITE.url, r"^https://[^/]+/(?:[^/]+/)*$")

    def test_tagline_follows_decision_11(self) -> None:
        self.assertEqual(SITE.tagline, "מדריך אישי לברלין, בעברית")

    def test_email_is_empty_or_an_address(self) -> None:
        # Set once here (#45); still to be chosen (docs/PLAN.md §10).
        if SITE.email:
            self.assertRegex(SITE.email, EMAIL_ADDRESS)

    def test_no_offer_until_one_is_defined(self) -> None:
        self.assertIsNone(SITE.offer)

    def test_the_about_page_has_its_copy(self) -> None:
        self.assertEqual(SITE.about_title, "נעים מאוד, אפרים")
        self.assertTrue(SITE.about_lead)
        self.assertTrue(SITE.about_why)


class LinesTest(unittest.TestCase):
    def test_the_five_lines_in_order(self) -> None:
        self.assertEqual(list(SITE.lines), ["start", "jewish", "nature", "art", "walks"])

    def test_every_line_has_a_name_a_colour_and_an_intro(self) -> None:
        for key, line in SITE.lines.items():
            with self.subTest(line=key):
                self.assertRegex(key, SLUG)
                self.assertTrue(line.name)
                self.assertRegex(line.colour, r"^#[0-9A-F]{6}$")
                self.assertTrue(line.intro)

    def test_colours_follow_decision_19(self) -> None:
        self.assertEqual(
            {key: line.colour for key, line in SITE.lines.items()},
            {
                "start": "#F2C200",
                "jewish": "#1F5FA8",
                "nature": "#2E7D4F",
                "art": "#C8412B",
                "walks": "#6B3FA0",
            },
        )

    def test_every_line_has_its_own_one_letter_badge(self) -> None:
        badges = [line.badge for line in SITE.lines.values()]

        self.assertEqual(len(badges), len(set(badges)))
        for badge in badges:
            self.assertRegex(badge, r"^[א-ת]$")

    def test_the_kinds(self) -> None:
        self.assertEqual(SITE.kinds, ("מקום", "מסלול", "מדריך", "טיפ"))


class TagsTest(unittest.TestCase):
    def test_every_tag_has_its_own_address_name(self) -> None:
        names = list(SITE.tags.values())

        self.assertEqual(len(names), len(set(names)))
        for tag, name in SITE.tags.items():
            with self.subTest(tag=tag):
                self.assertRegex(name, SLUG)
                self.assertEqual(tag, tag.strip())


if __name__ == "__main__":
    unittest.main()
