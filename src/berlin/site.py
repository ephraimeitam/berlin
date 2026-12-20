"""What the site says about itself: name, tagline, author, intro, tags.

Decided in #8 and recorded in docs/PLAN.md §10. Tags were added in #27; the lines
and kinds in #39 (decisions 16 and 19).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Line:
    """One topic of the site (decision 16): its Hebrew name, colour, intro and the one
    letter of its badge (from the approved sketches; for "start", chosen in #43)."""

    name: str
    colour: str
    intro: str
    badge: str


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
    author_line: str = ""


SITE = Site(
    name="איך בין איין ברלינר",
    tagline="מדריך אישי לברלין, בעברית",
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
    # has the signal yellow.
    # DRAFT intros (#40), for the author to edit. Jewish follows the approved sketch.
    lines={
        "start": Line(
            "מתחילים כאן",
            "#F2C200",
            "לפני שנוסעים, כמה דברים שכדאי לדעת. איך נוסעים בתחבורה הציבורית, "
            "באיזו שכונה לישון, ולמה כדאי לקחת סיור, גם בפעם העשירית.",
            "ה",
        ),
        "jewish": Line(
            "ברלין היהודית",
            "#1F5FA8",
            "לפני המלחמה חיו בעיר כ־160 אלף יהודים. מה שנשאר מהם פזור ברחובות: "
            "שלט על בית, בית כנסת שחציו חסר, רציף רכבת. "
            "כאן אני אוסף את המקומות ואת הסיפורים.",
            "י",
        ),
        "nature": Line(
            "אגמים, יערות וטבע",
            "#2E7D4F",
            "בתוך ברלין ומסביבה יש עשרות אגמים, רובם טובלים ביער. "
            "ביום חם הברלינאים קופצים למים, וכדאי להצטרף אליהם. "
            "כאן האגמים והיערות שאני הכי אוהב.",
            "ט",
        ),
        "art": Line(
            "אמנות ומוזיאונים",
            "#C8412B",
            "בונקר שהפך לגלריה, וילה של צייר, ומקומות קטנים ששווים אש. "
            "לא המוזיאונים הגדולים שכולם מכירים, אלא אלה שכדאי לא לפספס.",
            "א",
        ),
        "walks": Line(
            "מסלולים ושכונות",
            "#6B3FA0",
            "ימי הליכה מוכנים, עם תחנת התחלה ומה רואים בדרך. ושכונות שכדאי להכיר לאט, ברגל.",
            "מ",
        ),
    },
    kinds=("מקום", "מסלול", "מדריך", "טיפ"),
    # One line for the author box under an article; from the approved sketch (#42).
    author_line="נוסע לברלין בכל קיץ מאז 2018, ומחפש את הסיפורים שמאחורי המקומות.",
)
