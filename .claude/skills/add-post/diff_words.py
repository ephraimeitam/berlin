"""Show every word that differs between a post's source text and its post.txt.

    python3 -I .claude/skills/add-post/diff_words.py SOURCE POST

Both files may start with a header ending in a "---" line; only the text after it
is compared. Whitespace and paragraph breaks are ignored, so the output lists only
words removed (-) and added (+), with a few words of context around each change.
"""

import difflib
import sys
from pathlib import Path

CONTEXT = 3


def body_words(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").removeprefix("﻿").splitlines()
    if "---" in (line.strip() for line in lines):
        start = next(i for i, line in enumerate(lines) if line.strip() == "---") + 1
        lines = lines[start:]
    return " ".join(lines).split()


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    source, post = (body_words(Path(arg)) for arg in sys.argv[1:])
    matcher = difflib.SequenceMatcher(a=source, b=post, autojunk=False)
    changes = 0
    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        changes += 1
        before = " ".join(source[max(0, a1 - CONTEXT) : a1])
        after = " ".join(source[a2 : a2 + CONTEXT])
        print(f"… {before}")
        if a1 < a2:
            print(f"  - {' '.join(source[a1:a2])}")
        if b1 < b2:
            print(f"  + {' '.join(post[b1:b2])}")
        print(f"  {after} …\n")
    print(f"{changes} change(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
