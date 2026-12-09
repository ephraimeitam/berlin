"""The stylesheet and template follow the right-to-left rules in CLAUDE.md."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLE = ROOT / "static" / "style.css"
TEMPLATE = ROOT / "templates" / "page.html"

PHYSICAL = re.compile(r"\b(left|right)\b", re.IGNORECASE)
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


class StyleTest(unittest.TestCase):
    def test_css_uses_logical_properties_only(self) -> None:
        css = COMMENT.sub("", STYLE.read_text(encoding="utf-8"))
        found = [
            f"line {number}: {line.strip()}"
            for number, line in enumerate(css.splitlines(), start=1)
            if PHYSICAL.search(line)
        ]

        self.assertEqual(found, [], "use inline-start / inline-end instead")

    def test_template_is_hebrew_rtl(self) -> None:
        html = TEMPLATE.read_text(encoding="utf-8")

        self.assertIn('<html lang="he" dir="rtl">', html)
        self.assertNotIn('href="/', html)
        self.assertNotIn('src="/', html)


if __name__ == "__main__":
    unittest.main()
