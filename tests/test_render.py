import unittest

from berlin.render import Page, isolate_latin, render_page, root
from berlin.site import Site

TEMPLATE = (
    '<title>$title</title><a href="$root">$site_name</a><p>$tagline</p>$content<p>$author</p>'
)
SITE = Site(name="אתר", tagline="Ich bin ein Berliner, פעם בשנה", author="אפרים", intro=("שלום",))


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

    def test_leaves_hebrew_alone(self) -> None:
        self.assertEqual(isolate_latin("פעם בשנה"), "פעם בשנה")

    def test_escapes_without_breaking_entities(self) -> None:
        self.assertEqual(
            isolate_latin("<b> & don't"),
            '&lt;<bdi dir="ltr">b</bdi>&gt; &amp; <bdi dir="ltr">don&#x27;t</bdi>',
        )


class RenderPageTest(unittest.TestCase):
    def test_home_page_title_is_the_site_name(self) -> None:
        html = render_page(TEMPLATE, Page(content="<p>x</p>", depth=0), SITE)

        self.assertIn("<title>אתר</title>", html)
        self.assertIn('href="./"', html)
        self.assertIn("<p>x</p>", html)

    def test_page_title_comes_before_the_site_name(self) -> None:
        html = render_page(TEMPLATE, Page(content="", depth=2, title="טמפלהוף"), SITE)

        self.assertIn("<title>טמפלהוף · אתר</title>", html)
        self.assertIn('href="../../"', html)

    def test_escapes_text_but_not_content(self) -> None:
        site = Site(name="A & B", tagline="", author="<x>", intro=())

        html = render_page(TEMPLATE, Page(content="<em>ok</em>", depth=0, title="<i>"), site)

        self.assertIn("<title>&lt;i&gt; · A &amp; B</title>", html)
        self.assertIn("<p>&lt;x&gt;</p>", html)
        self.assertIn("<em>ok</em>", html)


if __name__ == "__main__":
    unittest.main()
