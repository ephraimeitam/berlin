import tempfile
import unittest
from pathlib import Path

from berlin.build import build


class BuildTest(unittest.TestCase):
    def test_writes_a_hebrew_rtl_home_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            index = build(Path(tmp) / "_site")

            html = index.read_text(encoding="utf-8")
            self.assertEqual(index.name, "index.html")
            self.assertIn('<html lang="he" dir="rtl">', html)

    def test_creates_missing_output_folders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            index = build(Path(tmp) / "nested" / "_site")

            self.assertTrue(index.is_file())


if __name__ == "__main__":
    unittest.main()
