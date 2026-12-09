"""What the site says about itself: name, tagline, author, intro, tags.

Decided in #8 and recorded in docs/PLAN.md §10. Tags were added in #27.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Site:
    """``url`` is the site's full address, ending in a slash; link previews, the feed
    and the sitemap need absolute addresses. ``tags`` maps every tag a post may use
    (Hebrew, as readers see it) to the Latin name in its page's address,
    ``tags/<name>/``."""

    name: str
    tagline: str
    author: str
    intro: tuple[str, ...]
    url: str
    tags: Mapping[str, str] = field(default_factory=dict)


SITE = Site(
    name="איך בין איין ברלינר",
    tagline="Ich bin ein Berliner, פעם בשנה",
    author="אפרים",
    intro=(
        "אני אפרים. מאז 2018 אני נוסע לברלין בכל שנה, לחופשה של שבוע עד שלושה.",
        "בשנים האחרונות כתבתי על הנסיעות פוסטים בקבוצת מטיילים בפייסבוק: "
        "שכונות, מוזיאונים, אוכל ומקומות שלא מוצאים במדריכים. כאן הם מסודרים לפי נסיעה.",
    ),
    url="https://ephraimeitam.github.io/berlin/",
    # A new tag needs a line here, or the build stops (docs/PLAN.md §5).
    tags={
        "אגמים": "lakes",
        "אמנות": "art",
        "בתי כנסת": "synagogues",
        "היסטוריה": "history",
        "היסטוריה יהודית": "jewish-history",
        "טבע": "nature",
        "טיפים": "tips",
        "לינה": "accommodation",
        "מוזיאונים": "museums",
        "מיטה": "mitte",
        "סרטים": "films",
        "שכונות": "neighbourhoods",
        "תחבורה": "transport",
    },
)
