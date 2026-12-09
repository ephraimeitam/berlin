"""Entry point: turn posts/ into a static site in _site/.

For now this writes a placeholder page; the real pages arrive in M1 (docs/PLAN.md §7).
"""

from pathlib import Path

DEFAULT_OUTPUT = Path("_site")

PLACEHOLDER = """<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ברלין</title>
</head>
<body>
<main>
<h1>ברלין</h1>
<p>האתר בבנייה.</p>
</main>
</body>
</html>
"""


def build(output: Path = DEFAULT_OUTPUT) -> Path:
    """Write the site into ``output`` and return the path of its home page."""
    output.mkdir(parents=True, exist_ok=True)
    index = output / "index.html"
    index.write_text(PLACEHOLDER, encoding="utf-8")
    return index


def main() -> None:
    index = build()
    print(f"Wrote {index}")
