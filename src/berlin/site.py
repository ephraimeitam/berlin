"""What the site says about itself: name, tagline, author, intro.

Decided in #8 and recorded in docs/PLAN.md §10.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Site:
    name: str
    tagline: str
    author: str
    intro: tuple[str, ...]


SITE = Site(
    name="איך בין איין ברלינר",
    tagline="Ich bin ein Berliner, פעם בשנה",
    author="אפרים",
    intro=(
        "אני אפרים. מאז 2018 אני נוסע לברלין בכל שנה, לחופשה של שבוע עד שלושה.",
        "בשנים האחרונות כתבתי על הנסיעות פוסטים בקבוצת מטיילים בפייסבוק: "
        "שכונות, מוזיאונים, אוכל ומקומות שלא מוצאים במדריכים. כאן הם מסודרים לפי נסיעה.",
    ),
)
