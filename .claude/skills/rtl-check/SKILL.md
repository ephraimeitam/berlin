---
name: rtl-check
description: Build the site, open its pages in the browser at phone and desktop width, and check Hebrew right-to-left layout, mixed Hebrew and Latin text, photos, overflow and dark mode. Use after changing the template, the stylesheet or how pages are rendered, before opening a PR that touches them.
---

# RTL check

The tests catch physical CSS properties and root-absolute links. They do not catch a German street name that flips the punctuation around it, a photo that overflows on a phone, or an arrow pointing the wrong way. This skill is the visual pass.

Argument (optional): page paths to check, e.g. `/ /jewish/ /jewish/haus-der-liebe/`. Without one, check the home page, all five line pages (`/start/`, `/jewish/`, `/nature/`, `/art/`, `/walks/`), one article page with photos, the map and the tags page and the search page (and, once it exists, the about page), plus any page whose source changed on this branch (`git diff --name-only main...HEAD`).

## Setup

1. `uv run build`, then start the preview server with the `berlin-serve` configuration in `.claude/launch.json` (it runs `uv run serve` on port 8000).
2. The preview is served at the domain root, like the live site at `berlin.ephraimeitam.com`. Links must still be relative, so the site works at any base path: a root-absolute link (`/...`) is a defect even though it works here.
3. Rebuild after every change to a template, the stylesheet or a post; the server does not rebuild by itself.

## For each page, at 375px wide and at desktop width

**Direction and alignment**

- Text starts at the right edge. The site name is at the top right.
- Lists and tags flow from the right.

**Header and footer (every page)**

- Header: the site mark (yellow square with ב) and name at the top right; the search button (44px, round) at the left end. At 375px the links are hidden behind the menu button; tapping it opens a vertical list of "מתחילים כאן", the four lines and "מפה", each row at least 44px high, and tapping again closes it. At desktop width the links sit in one row and there is no menu button.
- The menu works without JavaScript: the toggle is a checkbox, so check it by clicking and with the keyboard (Tab to it, Space), and that its focus ring shows.
- Headings and the site name are in Frank Ruhl Libre (serif), text in Heebo: confirm with `document.fonts` that the faces loaded from `static/fonts/` and nothing was requested from another host (network panel).
- Footer: the name, the tagline "מדריך אישי לברלין, בעברית", "נכתב על ידי אפרים", and the links "מתחילים כאן", "מפה", "אודות וקשר" and "RSS", each at least 44px high.
- Links to pages that do not exist yet (see `PENDING` in `tests/test_build.py`) are expected to 404 until their issue lands; any other dead link is a defect.

**Article pages (check a walk, a place and a guide: `/walks/teufelsberg/`, `/jewish/haus-der-liebe/`, `/start/public-transport/`)**

- Above the title: the main line (linked) and the kind, at the start (right) edge. Under the lead: the colour marks, line names, the author's first name and "נבדק בשטח ב<month> <year>". No publication date anywhere.
- Photos: on desktop the cover is large at the right with two photos in a column at its left; on a phone they are stacked at full width. "כל N התמונות" (only when there are more than three) opens the rest; each photo opens at full size.
- On desktop the text is at the right and the "בקצרה" and places boxes at the left; on a phone "בקצרה" comes first, then the text, then the places box. Number ranges such as "2–5 שעות" read 2 then 5 from the left.
- A walk's headings are numbered stops, the circles at the right edge of the text with the vertical line in the line's colour running down through them; other kinds have plain headings.
- "פתחו במפה" opens `/map/?article=<slug>` with only that article's places and a "כל המקומות" link; the article page itself loads no map script and no tiles.
- Author box with the first name and the "עוד עליי" link; three related articles with a cover, a colour mark and the line name; no previous / next links.

**Line pages (`/start/`, `/jewish/`, `/nature/`, `/art/`, `/walks/`)**

- The band in the line's colour spans the full width; the badge, name and intro start at the right edge, the counts are at the left end (below the intro on a phone). On "מתחילים כאן" the band is yellow with dark text. Text on the band is readable in light and dark.
- The filter buttons ("הכול", then one per kind) start at the right, are at least 44px high, and filtering hides and shows cards; "לראות את כולם במפה" is at the left end. With JavaScript off, the buttons are absent and every card shows. A line with one kind has no buttons.
- Cards: the photo at the right edge, the text beside it; one column on a phone, several on desktop; every article of the line is there.
- "עוד קווים": the other four lines as pills with their colour badge; each pill is at least 44px high. The current line is marked in the header.
- Home page: the hero photo fills the band, the headline and the two buttons stay readable over it in light and dark, and the buttons are at least 44px high; the yellow band lists the three start articles; the four line cards, the featured article, the three more articles and the dark map band wrap to one column at 375px without horizontal scroll; the featured article's chips show "2–5 שעות" with the digits in order; the map dots are inside their box and the dark band stays dark in light mode.
- Search page (`/search/`): the box is full width and right-aligned, a Hebrew query such as "בונקר" returns the article, and its results open the article at its new address.
- Old addresses (`/2024/`, `/2024/haus-der-liebe/`) show "הכתובת השתנתה" and move to the home page or the article.

**Mixed-direction text**

- German and English names (`Tempelhofer Feld`, `Ich bin ein Berliner`) read left to right and do not drag punctuation to the wrong end of the Hebrew sentence.
- Dates in digits, prices, opening hours and URLs are not split or reversed.
- A sentence that ends in a Latin word keeps its full stop at the left end.

**Layout**

- No horizontal scroll at 375px. No text cut off or overlapping.
- Photos fit the width, keep their proportions and load lazily below the first screen.
- Tap targets (previous / next, tags) are at least 44px high on a phone.
- On desktop, the text column stays a comfortable reading width.

**Dark mode**

- Switch the emulated color scheme to dark and repeat the alignment and contrast checks. Links, the site name, the menu button and the search button stay readable; the yellow mark keeps dark ink on it.

## Source check

Search the changed templates and render code for physical directions the tests cannot see, such as inline `style` attributes or class names: `left`, `right`, `text-align: left`, `float`.

## Report

List each problem with the page, the width, the color scheme, what is wrong and a screenshot. Separate real defects from matters of taste. If nothing is wrong, say which pages, widths and schemes were checked. Reset the viewport to desktop and stop the preview server when done.
