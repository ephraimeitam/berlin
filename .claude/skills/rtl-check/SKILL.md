---
name: rtl-check
description: Build the site, open its pages in the browser at phone and desktop width, and check Hebrew right-to-left layout, mixed Hebrew and Latin text, photos, overflow and dark mode. Use after changing the template, the stylesheet or how pages are rendered, before opening a PR that touches them.
---

# RTL check

The tests catch physical CSS properties and root-absolute links. They do not catch a German street name that flips the punctuation around it, a photo that overflows on a phone, or an arrow pointing the wrong way. This skill is the visual pass.

Argument (optional): page paths to check, e.g. `/ /2024/ /2024/haus-der-liebe/`. Without one, check the home page, one trip page, one post page with photos, the map and the tags page (and, once they exist, a line page, "מתחילים כאן", the about page and the search page), plus any page whose source changed on this branch (`git diff --name-only main...HEAD`).

## Setup

1. `uv run build`, then start the preview server with the `berlin-serve` configuration in `.claude/launch.json` (it runs `uv run serve` on port 8000).
2. The preview is served at the domain root, but the live site is under `/berlin/`. Links must be relative, so anything that works here only because it is at the root is a defect.
3. Rebuild after every change to a template, the stylesheet or a post; the server does not rebuild by itself.

## For each page, at 375px wide and at desktop width

**Direction and alignment**

- Text starts at the right edge. The site name is at the top right.
- Previous / next: the older post is on the right with an arrow pointing right (→), the newer one on the left with an arrow pointing left (←).
- Lists and tags flow from the right.

**Header and footer (every page)**

- Header: the site mark (yellow square with ב) and name at the top right; the search button (44px, round) at the left end. At 375px the links are hidden behind the menu button; tapping it opens a vertical list of "מתחילים כאן", the four lines and "מפה", each row at least 44px high, and tapping again closes it. At desktop width the links sit in one row and there is no menu button.
- The menu works without JavaScript: the toggle is a checkbox, so check it by clicking and with the keyboard (Tab to it, Space), and that its focus ring shows.
- Headings and the site name are in Frank Ruhl Libre (serif), text in Heebo: confirm with `document.fonts` that the faces loaded from `static/fonts/` and nothing was requested from another host (network panel).
- Footer: the name, the tagline "מדריך אישי לברלין, בעברית", "נכתב על ידי אפרים", and the links "מתחילים כאן", "מפה", "אודות וקשר" and "RSS", each at least 44px high.
- Links to pages that do not exist yet (see `PENDING` in `tests/test_build.py`) are expected to 404 until their issue lands; any other dead link is a defect.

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
