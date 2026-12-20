"""What the site says about itself: name, tagline, author, intro, tags.

Decided in #8 and recorded in docs/PLAN.md §10. Tags were added in #27; the lines
and kinds in #39 (decisions 16 and 19).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Line:
    """One topic of the site (decision 16): its Hebrew name, colour, intro and the one
    letter of its badge (from the approved sketches; for "start", chosen in #43). ``photo``
    is an optional (slug, file name) pair for its card on the home page; without it the
    card uses the cover of the line's first article that has photos."""

    name: str
    colour: str
    intro: str
    badge: str
    photo: tuple[str, str] = ("", "")


@dataclass(frozen=True)
class Offer:
    """The offer on the home page (decision 22): a title, a sentence and a button.
    ``href`` is relative to the site root (such as ``about/``) or a full ``https:`` or
    ``mailto:`` address."""

    title: str
    text: str
    label: str
    href: str


@dataclass(frozen=True)
class Site:
    """``url`` is the site's full address, ending in a slash; link previews, the feed
    and the sitemap need absolute addresses. ``tags`` maps every tag a post may use
    (Hebrew, as readers see it) to the Latin name in its page's address,
    ``tags/<name>/``. ``lines`` maps each line's Latin name, as a post's ``line`` and
    ``also`` give it, to the line; ``kinds`` lists what an article may be.

    The home page (#44, docs/PLAN.md §4): ``headline`` and ``hero_line`` sit over
    ``hero_photo``, a (slug, file name) pair naming a photo of an article;
    ``featured`` is the slug of the featured article and ``more`` the slugs of the
    three under "עוד מקומות שאהבתי". ``intro`` is the text of the short about section,
    under ``about_title``. A slug or photo that does not exist stops the build.

    The about page (#45): ``about_lead`` under its title, ``about_why`` the paragraphs
    under "למה האתר הזה", and ``email`` the address in its "כתבו לי" box, set only here;
    while it is empty the box is left out. The photo of the author is the first image in
    the ``about/`` folder beside ``posts/``; without one no picture is shown. ``offer``
    fills the reserved slot on the home page; while it is ``None`` the slot is empty."""

    name: str
    tagline: str
    author: str
    intro: tuple[str, ...]
    url: str
    tags: Mapping[str, str] = field(default_factory=dict)
    lines: Mapping[str, Line] = field(default_factory=dict)
    kinds: tuple[str, ...] = ()
    author_line: str = ""
    headline: str = ""
    hero_line: str = ""
    hero_photo: tuple[str, str] = ("", "")
    featured: str = ""
    more: tuple[str, ...] = ()
    about_title: str = ""
    about_lead: str = ""
    about_why: tuple[str, ...] = ()
    email: str = ""
    offer: Offer | None = None


SITE = Site(
    name="איך בין איין ברלינר",
    tagline="מדריך אישי לברלין, בעברית",
    author="אפרים",
    # The home page's copy is from the approved sketches (#44), for the author to edit.
    intro=(
        "מאז 2018 אני נוסע לברלין בכל קיץ, לשבוע עד שלושה. אני מחפש את מה שמחבר את העיר: "
        "היסטוריה, אמנות, אגמים, ושכונות שתיירים לא מגיעים אליהן. "
        "כאן אני מסדר את מה שלמדתי, כדי שגם אתם תתאהבו.",
    ),
    headline="ברלין, למי שכבר התאהב בה",
    hero_line="מקומות, סיפורים ומסלולים שלא מוצאים במדריכים הרגילים. "
    "מאת אפרים, שחוזר לעיר בכל קיץ מאז 2018.",
    hero_photo=("krumme-lanke", "01.jpg"),
    featured="teufelsberg",
    more=("boros", "fraenkelufer", "schlachtensee"),
    about_title="נעים מאוד, אפרים",
    # The about page's copy is from the approved sketch (#45), for the author to edit.
    about_lead="מאז 2018 אני נוסע לברלין בכל קיץ, לשבוע עד שלושה. כל ביקור אני מגלה עוד "
    "שכבה של העיר הזאת, ומאז שהתחלתי לכתוב עליה קשה לי להפסיק.",
    about_why=(
        "את ההמלצות כתבתי קודם בקבוצת מטיילים בפייסבוק. שם הן נקברו בפיד אחרי כמה ימים. "
        "כאן הן מסודרות לפי מה שמעניין אתכם: ברלין היהודית, אגמים ויערות, אמנות, "
        "ומסלולים בשכונות.",
        "כל מקום באתר ביקרתי בו בעצמי, ובכל כתבה כתוב מתי בדקתי אותו לאחרונה.",
    ),
    # Public on the about page. Still to be chosen (docs/PLAN.md §10); empty hides the box.
    email="",
    # The offer (decision 22) is not defined yet, so its slot on the home page stays empty.
    offer=None,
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
            ("boros", "01.jpg"),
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
