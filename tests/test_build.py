import tempfile
import unittest
from pathlib import Path

from berlin.build import build

ROOT = Path(__file__).resolve().parent.parent


class BuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.output = Path(self.tmp.name) / "nested" / "_site"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_writes_a_hebrew_rtl_home_page(self) -> None:
        index = build(self.output, ROOT)

        html = index.read_text(encoding="utf-8")
        self.assertEqual(index, self.output / "index.html")
        self.assertIn('<html lang="he" dir="rtl">', html)
        self.assertIn('href="./static/style.css"', html)

    def test_copies_the_static_files(self) -> None:
        build(self.output, ROOT)

        self.assertTrue((self.output / "static" / "style.css").is_file())
        self.assertTrue((self.output / "static" / "favicon.svg").is_file())

    def test_no_link_starts_at_the_domain_root(self) -> None:
        html = build(self.output, ROOT).read_text(encoding="utf-8")

        self.assertNotIn('href="/', html)
        self.assertNotIn('src="/', html)


if __name__ == "__main__":
    unittest.main()
