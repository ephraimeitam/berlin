"""The stylesheet and template follow the right-to-left rules in CLAUDE.md."""

import re
import unittest
from pathlib import Path

from berlin.site import SITE

ROOT = Path(__file__).resolve().parent.parent
STYLE = ROOT / "static" / "style.css"
TEMPLATE = ROOT / "templates" / "page.html"

PHYSICAL = re.compile(r"\b(left|right)\b", re.IGNORECASE)
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
FONTS = ROOT / "static" / "fonts"
ROOT_RULE = re.compile(r":root\s*\{(.*?)\n\s*\}", re.DOTALL)
DECLARATION = re.compile(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})\s*;")


def tokens(css: str) -> tuple[dict[str, str], dict[str, str]]:
    """The colour custom properties of light mode and, laid over them, of dark mode."""
    css = COMMENT.sub("", css)
    light_block, dark_block = ROOT_RULE.findall(css)[:2]
    light = dict(DECLARATION.findall(light_block))
    return light, {**light, **dict(DECLARATION.findall(dark_block))}


def luminance(colour: str) -> float:
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(foreground: str, background: str) -> float:
    a, b = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (a + 0.05) / (b + 0.05)


class StyleTest(unittest.TestCase):
    def test_css_uses_logical_properties_only(self) -> None:
        css = COMMENT.sub("", STYLE.read_text(encoding="utf-8"))
        found = [
            f"line {number}: {line.strip()}"
            for number, line in enumerate(css.splitlines(), start=1)
            if PHYSICAL.search(line)
        ]

        self.assertEqual(found, [], "use inline-start / inline-end instead")

    def test_colours_are_the_approved_ones(self) -> None:
        light, dark = tokens(STYLE.read_text(encoding="utf-8"))

        self.assertEqual(light["--bg"], "#f6f3ec")
        self.assertEqual(light["--text"], "#16181d")
        self.assertEqual(light["--yellow"], "#f2c200")
        self.assertEqual(
            [light[f"--line-{name}"] for name in ("jewish", "nature", "art", "walks")],
            ["#1f5fa8", "#2e7d4f", "#c8412b", "#6b3fa0"],
        )
        for name in ("--bg", "--text", "--accent", "--line-jewish", "--on-line"):
            self.assertIn(name, dark)
        self.assertNotEqual(dark["--bg"], light["--bg"])
        self.assertNotEqual(dark["--text"], light["--text"])

    def test_the_site_keeps_the_lines_colours_in_the_stylesheet(self) -> None:
        light, _ = tokens(STYLE.read_text(encoding="utf-8"))

        for key in ("jewish", "nature", "art", "walks"):
            self.assertEqual(SITE.lines[key].colour.lower(), light[f"--line-{key}"])
        self.assertEqual(SITE.lines["start"].colour.lower(), light["--yellow"])

    def test_text_has_enough_contrast_in_both_modes(self) -> None:
        light, dark = tokens(STYLE.read_text(encoding="utf-8"))
        for mode, palette in (("light", light), ("dark", dark)):
            pairs = [
                ("--text", "--bg"),
                ("--text", "--surface"),
                ("--muted", "--bg"),
                ("--muted", "--surface"),
                ("--accent", "--bg"),
                ("--accent", "--surface"),
                ("--accent", "--accent-soft"),
                ("--on-yellow", "--yellow"),
                ("--on-line", "--line-jewish"),
                ("--on-line", "--line-nature"),
                ("--on-line", "--line-art"),
                ("--on-line", "--line-walks"),
            ]
            for foreground, background in pairs:
                with self.subTest(mode=mode, pair=f"{foreground} on {background}"):
                    ratio = contrast(palette[foreground], palette[background])
                    self.assertGreaterEqual(ratio, 4.5, f"{ratio:.2f}:1")

    def test_fonts_are_local_woff2_with_swap_and_a_licence(self) -> None:
        css = COMMENT.sub("", STYLE.read_text(encoding="utf-8"))
        faces = re.findall(r"@font-face\s*\{(.*?)\}", css, re.DOTALL)

        self.assertEqual(len(faces), 4, "two families, Hebrew and Latin each")
        for face in faces:
            self.assertIn("font-display: swap", face)
            self.assertIn("unicode-range", face)
            (name,) = re.findall(r'url\("fonts/([\w-]+\.woff2)"\)', face)
            self.assertTrue((FONTS / name).is_file(), name)
        for licence in ("OFL-FrankRuhlLibre.txt", "OFL-Heebo.txt"):
            text = (FONTS / licence).read_text(encoding="utf-8")
            self.assertIn("SIL Open Font License", text)

    def test_template_is_hebrew_rtl(self) -> None:
        html = TEMPLATE.read_text(encoding="utf-8")

        self.assertIn('<html lang="he" dir="rtl">', html)
        self.assertNotIn('href="/', html)
        self.assertNotIn('src="/', html)


if __name__ == "__main__":
    unittest.main()
