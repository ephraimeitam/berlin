import re
import unittest

from berlin.site import SITE

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class SiteTest(unittest.TestCase):
    def test_url_is_the_full_address_ending_in_a_slash(self) -> None:
        self.assertRegex(SITE.url, r"^https://[^/]+/(?:[^/]+/)*$")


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
