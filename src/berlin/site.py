"""What the site says about itself: name, tagline, author, intro, tags.

Decided in #8 and recorded in docs/PLAN.md §10. Tags were added in #27; the lines
and kinds in #39 (decisions 16 and 19).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Line:
    """One topic of the site (decision 16). ``intro`` is a placeholder until #40."""

    name: str
    colour: str
    intro: str


@dataclass(frozen=True)
class Site:
    """``url`` is the site's full address, ending in a slash; link previews, the feed
    and the sitemap need absolute addresses. ``tags`` maps every tag a post may use
    (Hebrew, as readers see it) to the Latin name in its page's address,
    ``tags/<name>/``. ``lines`` maps each line's Latin name, as a post's ``line`` and
    ``also`` give it, to the line; ``kinds`` lists what an article may be."""

    name: str
    tagline: str
    author: str
    intro: tuple[str, ...]
    url: str
    tags: Mapping[str, str] = field(default_factory=dict)
    lines: Mapping[str, Line] = field(default_factory=dict)
    kinds: tuple[str, ...] = ()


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
    # The lines, in the order the header shows them. Colours are decision 19; "start"
    # has the signal yellow. The intros are placeholders, written in #40.
    lines={
        "start": Line("מתחילים כאן", "#F2C200", "מדריכים מעשיים לפני הנסיעה ובדרך."),
        "jewish": Line("ברלין היהודית", "#1F5FA8", "מקומות וסיפורים של יהודים בברלין."),
        "nature": Line("אגמים, יערות וטבע", "#2E7D4F", "מים וירוק בתוך העיר ומסביבה."),
        "art": Line("אמנות ומוזיאונים", "#C8412B", "מוזיאונים, גלריות ואמנות בעיר."),
        "walks": Line("מסלולים ושכונות", "#6B3FA0", "מסלולים ברגל ושכונות שכדאי להכיר."),
    },
    kinds=("מקום", "מסלול", "מדריך", "טיפ"),
)
