# Berlin — project plan

A personal guide to Berlin, in Hebrew, for people who love the city: places, stories and walks off the usual tourist routes. It is built from the posts I have written about my yearly trips (every year since 2018, one to three weeks each), first published in a Facebook travellers' group.

The site is organised by what a reader wants to do in the city, not by when I wrote: each post becomes an article that stands on its own (decided 20 December 2026, replacing the first version's trip-by-trip diary). Later it will also market my trip-planning consultations, and perhaps tours (§3, decision 22).

## 1. Goals

1. Someone who loves Berlin can learn from the site and enjoy it: every article stands on its own, with its photos and the practical details (how to get there, how long it takes), readable on a phone.
2. Readers find things by topic, on a map and by search. The year a post was written is not how the site is organised.
3. Adding an article takes minutes: a folder, the text, the photos, a pull request.
4. The site costs nothing to run and does not depend on any service besides GitHub.
5. The structure and design can carry a marketing offer later (consultations, maybe tours) without being rebuilt.

**Not goals:** comments, accounts, a CMS or admin screen, analytics, multiple languages.

## 2. Scale

15 posts today (2022–2026), a few more each year. The design should stay comfortable at around 100 posts. Photos are the bulk of the size.

## 3. Decisions

| #   | Topic                | Decision                                                                                                       | Why                                                                                                       |
| --- | -------------------- | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| 1   | Hosting              | GitHub Pages, deployed by GitHub Actions, at the custom domain `berlin.ephraimeitam.com`                       | Free, versioned, no server. The domain is registered at Porkbun; a `CNAME` record for `berlin` points to `ephraimeitam.github.io` (#54) |
| 2   | How pages are made   | A small Python build script that renders static HTML from one template                                         | Hand-written HTML repeats the layout in every page; a framework (Astro, Jekyll) is more than 20 posts need |
| 3   | Post source format   | Plain text with a short header, one folder per post (see §5)                                                   | Facebook posts are plain text; no Markdown needed. Easy to paste.                                         |
| 4   | Python tooling       | `uv` for Python 3.12 and dependencies; `ruff` (lint, format), `mypy`, `unittest`                               | `uv` is installed; system Python is 3.9                                                                   |
| 5   | Runtime dependencies | Pillow only (image resizing). The rest is the standard library.                                                | Keeps the build readable and long-lived                                                                   |
| 6   | Content language     | Hebrew, right-to-left                                                                                          | The posts are in Hebrew                                                                                   |
| 7   | Development language | English: code, comments, commits, PRs, issues, docs                                                            | Same convention as my other projects                                                                      |
| 8   | What is imported     | My own posts only. No comments, no other members' names or posts.                                              | Comments are other people's content                                                                       |
| 9   | Repository           | `ephraimeitam/berlin`, public since the first deploy (#12); Pages on the Free plan needs it                     | History reviewed before going public: no third parties, group links or photo locations (#12)             |
| 10  | Workflow             | One issue per change, one branch and PR per issue, no direct pushes to `main`                                  | Same as my other projects                                                                                 |
| 11  | Site name            | "איך בין איין ברלינר" (`src/berlin/site.py`). The tagline "Ich bin ein Berliner, פעם בשנה" gives way to "מדריך אישי לברלין, בעברית", and the home page leads with "ברלין, למי שכבר התאהב בה" | A play on Kennedy's 1963 speech (decided in #12). The tagline changed with the guide redesign (20 December 2026) |
| 12  | How I am named       | First name only, in the intro and the footer                                                                   | Decided 9 December 2026                                                                                   |
| 13  | Font                 | Replaced by decision 18. Was: the system's Hebrew font; nothing downloaded                                     | Decided 9 December 2026; replaced 20 December 2026                                                        |
| 14  | Map                  | Leaflet 1.9.4 kept in `static/leaflet/` (not a CDN); tiles from OpenStreetMap, on the map page only, with its attribution | The one exception to goal 4: a map needs tiles, and OpenStreetMap is free and open (decided in #29)       |
| 15  | Search               | Pagefind (`pagefind[bin]`, a dev dependency) indexes post titles and text after the build; its UI is on its own page, `/search/` (moved from the home page in #44) | Runs in the browser from files in the site; no service. Hebrew has no stemmer, so prefixes are not matched (decided in #30) |
| 16  | Site structure       | Four topics, called lines, plus "מתחילים כאן" for the practical guides: ברלין היהודית (`jewish`), אגמים, יערות וטבע (`nature`), אמנות ומוזיאונים (`art`), מסלולים ושכונות (`walks`), and `start`. Each article has one main line and may also be listed in others. No pages by year | Readers come to learn about the city and enjoy it, not to follow my trips. Approved in the design sketches, 20 December 2026 |
| 17  | No food topic        | The site does not cover restaurants or food                                                                    | I keep kosher, so I do not write about them. Lines are added when the content calls for one (20 December 2026) |
| 18  | Fonts                | Frank Ruhl Libre for headings, Heebo for text, kept as `woff2` files in `static/fonts/` (Hebrew and Latin subsets), not loaded from Google | A recognisable look for a site that will market itself, and still no third-party requests (goal 4). Both fonts are under the SIL Open Font License (20 December 2026) |
| 19  | Look                 | Warm paper `#F6F3EC`, ink `#16181D`, signal yellow `#F2C200` for "מתחילים כאן" and calls to action, and one colour per line, like the U-Bahn lines: blue `#1F5FA8`, green `#2E7D4F`, red `#C8412B`, purple `#6B3FA0`. Dark mode stays | Approved in the design sketches, 20 December 2026 |
| 20  | Dates                | An article shows no publication date. It shows "נבדק בשטח ב<month year>", the last time its details were checked | An article should not look out of date because of when it was posted |
| 21  | Addresses            | Articles at `/<line>/<slug>/` (e.g. `/jewish/haus-der-liebe/`). The old `/<year>/<slug>/` and `/<year>/` addresses become redirect pages | Addresses follow the new structure; old links keep working |
| 22  | Marketing            | Trip-planning consultations, and perhaps tours later. For now the about page carries my email, for questions and trip planning, and the footer links to it. Articles have no call to action. One slot on the home page is reserved for the offer and stays hidden until it is defined | An email address needs no service (goal 4) and keeps the articles free of selling. Decided 20 December 2026 |

## 4. Architecture

```
posts/                      source content, one folder per post
  2023-05-14-tempelhof/
    post.txt                header + text
    01.jpg 02.jpg           original photos, in display order
src/berlin/                 the build package
  content.py                read and validate posts (pure, tested)
  render.py                 fill the template (pure, tested)
  images.py                 resize photos with Pillow
  build.py                  entry point: posts/ -> _site/
about/                      optional: my photo for the about page (#45)
templates/                  page.html and its partials
static/                     style.css, favicon, map.js, leaflet/ (Leaflet's files and licence), fonts/ (the two fonts and their licence)
tests/                      unittest
_site/                      build output (git-ignored)
.cache/photos/              resized photos, reused while the original is unchanged (git-ignored)
```

- `uv run build` writes `_site/` and then runs Pagefind over it, which adds the search index in `_site/pagefind/`. `uv run serve` serves it on `http://localhost:8000` for preview.
- The site lives at `https://berlin.ephraimeitam.com/` (#54); GitHub redirects the old address, `https://ephraimeitam.github.io/berlin/`, to it. Every link is still relative, so the site works at any base path, as it did under `/berlin/`. The full address is set once, as `url` in `src/berlin/site.py`, for what needs absolute addresses: link previews (Open Graph; a post's first photo is its image), the feed and the sitemap (#31).
- GitHub Actions: on every PR, run the checks and the build; on `main`, build and deploy to Pages.

### Pages

| Page             | URL                    | Contents                                                     |
| ---------------- | ---------------------- | ------------------------------------------------------------ |
The layout of these pages follows the design sketches approved on 20 December 2026 (M4).

| Page             | URL                    | Contents                                                     |
| ---------------- | ---------------------- | ------------------------------------------------------------ |
| Home             | `/`                    | A headline over a large photo, "מתחילים כאן", the four lines, a featured walk, more articles, the map, a short about, and (later) the offer. The offer's slot renders only when `offer` is set in `src/berlin/site.py` (an `Offer`: title, text, button label and link); it is `None` until the offer is defined (#45). The photo, the featured article, the three more and the about text are set in `src/berlin/site.py` (`hero_photo`, `featured`, `more`, `intro`); a line's card photo defaults to the cover of its first article with photos and can be set with `Line.photo`. A name that does not exist stops the build |
| Start here       | `/start/`              | The practical guides: transport, where to stay, tours        |
| Line             | `/jewish/`             | A band in the line's colour with its badge, name, intro and counts; its articles as cards (main line or `also`), filtered by kind with buttons that need JavaScript; a link to the map showing only its places (`/map/?line=jewish`); links to the other lines |
| Article          | `/jewish/haus-der-liebe/` | Line, kind and area; title, lead, "checked on" month; photos; text (a walk's headings are numbered stops); an "in short" box of facts; its places, linked to the map page (`/map/?article=<slug>` shows only them); related articles (same main line first, then shared lines and tags); the author box |
| About            | `/about/`              | Who I am, why I write, and my email for questions and trip planning; the footer links to it as "אודות וקשר", the home page's about section as "עוד עליי". The text and the address are set in `src/berlin/site.py` (`about_lead`, `about_why`, `email`); while `email` is empty the "כתבו לי" box is left out. My photo is the first image in `about/` beside `posts/`, resized like the posts' photos; without one the page shows no picture (#45) |
| Search           | `/search/`             | The Pagefind search; the search button in the header opens it |
| Tags             | `/tags/`               | Every tag with its post count; secondary, linked from articles |
| Tag              | `/tags/lakes/`         | Every article with that tag                                  |
| Map              | `/map/`                | Every place on a map, each linked to its article; also as a list |
| Feed             | `/feed.xml`            | RSS 2.0: every article, newest first, with its lead          |
| Sitemap          | `/sitemap.xml`         | Every page's full address, for search engines                |
| Redirects        | `/2024/`, `/2024/<slug>/` | Old addresses, each sending the reader to the new one     |

## 5. Post format

```
title: מהר השטן לרציף 17: יום ביער גרונוולד
date: 2026-07-18
trip: 2026
line: walks
also: jewish, nature
kind: מסלול
area: גרונוולד
lead: תל שנבנה מהריסות העיר, תחנת ריגול, אנדרטה שקטה ואגם ביער לסיום.
fact: משך | 2–5 שעות
fact: מתחילים | S3 · Heerstraße
checked: 2026-07
tags: טבע, היסטוריה
places: Teufelsberg | 52.4977, 13.2430
---
הטקסט של הכתבה.

שורה ריקה מפרידה בין פסקאות.

## הר השטן

כותרת מתחילה ב־## בתחילת שורה.
```

- `title`, `date` and `trip` are required. `tags` and `places` are optional; `places` may repeat.
- Added in M4 (decisions 16 and 20): `line` (required), the Latin name of the article's main line: `start`, `jewish`, `nature`, `art` or `walks`. `also` (optional) lists other lines it appears in. `kind` (required) is מקום, מסלול, מדריך or טיפ. `area` (optional) is the neighbourhood, or כל העיר. `lead` (required) is one sentence under the title and on cards. `fact` (optional, repeats) is a label and a value for the "in short" box. `checked` (required) is the year and month the details were last checked. `cover` (optional) names the photo for cards and link previews; by default it is the first.
- `line`, `kind`, `lead` and `checked` are required since #40, which filled them in every post. `also` cannot repeat `line` or list a line twice. `cover` is a file name in the post's folder. `checked` is `YYYY-MM`. An empty value is a mistake: leave the line out.
- A line that starts with `## ` is a heading. In a מסלול article the headings are its numbered stops.
- `date` and `trip` are kept as a record and order the feed, but are not shown.
- `date` is the day the post was published on Facebook; `trip` is the year of the trip it belongs to (decided in #11).
- Tags are in Hebrew, since readers see them. Each tag has a Latin name for its page's address, listed in `src/berlin/site.py`; a post with a tag that is not listed stops the build, so a new tag needs a line there (decided in #27).
- Web and email addresses in the text become links by themselves. `[label](target)` makes a link with its own label; the target is a web address, a `mailto:` address, or another post as its slug (e.g. `haus-der-liebe`), checked at build time (since #43; the old `<trip>/<slug>` form is an error). No other markup besides `## ` headings. (Labelled links were added in #11: "link in the comments" reads better as a Hebrew label than as a bare address, and one post links to another.)
- Each line of a Facebook post is a paragraph, so converted posts get a blank line between lines.
- The folder name gives the URL slug (`teufelsberg`), which must be unique across the site; the date prefix keeps folders in order.
- Photos are every image in the folder, in file-name order, resized at build time to 1600px and 800px wide with `srcset` and lazy loading.

## 6. Getting the posts out of Facebook

Collected through the browser, signed in to my account, reading only:

1. My Facebook activity log, filtered to group posts, lists every post I wrote in a group. The Berlin ones are picked from it.
2. Each post is opened on its own page and its full text, date and photo count are saved to `facebook-export/posts/` (git-ignored), one text file per post.
3. Photos are downloaded only after I approve the list.
4. I review each post before it becomes a `posts/<date>-<slug>/` folder: title, tags, and anything that only makes sense inside the group ("link in the comments").

Found on 9 December 2026: 15 posts from 2022 to 2026 (13 in "ברלין למטיילים - Berlin for Travelers", one each in two other Berlin groups) and their 64 photos (27 MB, up to 2048px). Two posts that only recommend a tour guide are left out, since third parties are not named (§9): 13 posts and 59 photos go on the site. The Facebook data export ("Download your information") remains a fallback if full-resolution photos are needed.

The raw material never enters the repository (`facebook-export/` is git-ignored).

## 7. Roadmap

Each row is one issue and one PR. Numbers are the roadmap order, not GitHub issue numbers.

### M0 — Foundation

| #   | Issue                                                                                     | Area  | GitHub                  |
| --- | ----------------------------------------------------------------------------------------- | ----- | ----------------------- |
| 1   | This plan, `CLAUDE.md`, PR and issue templates, pre-push hook, `plan-to-issues` skill     | docs  | PR #1 (done)            |
| 2   | GitHub setup: labels and milestones                                                       | infra | Done without an issue   |
| 3   | Python project with `uv`: package layout, ruff, mypy, unittest, a sample test             | infra | #2                      |
| 4   | CI on pull requests: lint, format, typecheck, tests, build; the `verify` skill            | infra | #3                      |

Row 2 was done directly (`gh label create`, `gh api .../milestones`): the issues for rows 3 and 4 needed the labels and the milestone to exist first.

**Result:** an empty project where every PR is checked automatically.

### M1 — First version online

| #   | Issue                                                                                     | Area    | GitHub |
| --- | ----------------------------------------------------------------------------------------- | ------- | ------ |
| 5   | Post format: read and validate `post.txt`, with tests for every error                     | content | #7     |
| 6   | Page template and style: RTL, Hebrew font, mobile first, dark mode; the `rtl-check` skill | design  | #8     |
| 7   | Build: post, trip and home pages; previous / next links; base path                        | build   | #9     |
| 8   | Photos: resize, `srcset`, lazy loading, tap to enlarge                                    | build   | #10    |
| 9   | Two or three posts entered by hand, to try the format on real content                     | content | #11    |
| 10  | Deploy to GitHub Pages (repository becomes public)                                        | infra   | #12    |

**Result:** the site is live with a few posts.

### M2 — All the posts

| #   | Issue                                                                       | Area    | GitHub |
| --- | --------------------------------------------------------------------------- | ------- | ------ |
| 11  | `add-post` skill: turn pasted text or a collected post and photos into a post folder and a PR | docs    | #20    |
| 12  | Import the 2024 posts (7 posts, 27 photos)                                  | content | #21    |
| 13  | Import the 2022, 2025 and 2026 posts (one each, 14 photos)                  | content | #22    |

Changed when the issues were created: the skill comes first, so the remaining posts are converted with it and test it on real content; converting and reviewing are one step per post, so the old rows "convert the collection" and "import and review, one PR per trip" became one issue per trip, with the three single-post trips together.

**Result:** every post is on the site, and next year's posts are easy to add.

### M3 — Finding things

| #   | Issue                                                    | Area     | GitHub |
| --- | -------------------------------------------------------- | -------- | ------ |
| 14  | Tag pages and tags on every post, a tag index            | build    | #27    |
| 15  | Places with checked coordinates in the posts             | content  | #28    |
| 16  | Map of places (Leaflet + OpenStreetMap)                  | build    | #29    |
| 17  | Search (Pagefind)                                        | build    | #30    |
| 18  | Social preview (Open Graph), RSS feed, sitemap           | build    | #31    |

Changed when the issues were created: the map row was split, since no post has coordinates yet and checking them is content work of its own (#28); tag URLs use Latin names mapped in `src/berlin/site.py`, and a `tags/` page lists every tag (#27).

### M4 — A guide, not a diary

The site is reorganised by topic and redesigned as a guide, following the design sketches approved on 20 December 2026 (decisions 16–22).

| #   | Issue                                                                                     | Area    | GitHub |
| --- | ----------------------------------------------------------------------------------------- | ------- | ------ |
| 19  | This plan: the guide redesign, decisions 16–22, the new pages and post format             | docs    | #38    |
| 20  | Post format: `line`, `also`, `kind`, `area`, `lead`, `fact`, `checked`, `cover`, `## ` headings; validated, with tests | content | #39    |
| 21  | Fill the new fields in all 13 posts; rewrite openings tied to a time ("שוב יולי ושוב ברלין"); write each line's intro | content | #40    |
| 22  | Design foundation: the two fonts in `static/fonts/`, the colours, the header with the lines and search, the footer, dark mode; update `rtl-check` | design  | #41    |
| 23  | Article page: lead, "checked on", photo grid, "in short" box, numbered stops on walks, its places linked to the map (no tiles on the page, decision 14), related articles, the author box | build   | #42    |
| 24  | Line pages and "מתחילים כאן"; the new addresses; redirect pages for the old post and year addresses; the map, feed and sitemap use the new addresses | build   | #43    |
| 25  | Home page in the new layout; search on its own page                                       | build   | #44    |
| 26  | About page with my email, linked from the footer; the reserved home-page slot for the offer (hidden until there is one) | build   | #45    |

**Result:** the site reads as a guide to Berlin, and has room for the offer.

### Later, maybe

- The offer (decision 22): trip-planning consultations, maybe tours; the home-page slot filled; whether articles get a call to action after all.
- More practical guides in "מתחילים כאן", such as what I would do on a first visit.
- New lines, when the content calls for one.

## 8. Skills

Adapted from the `wedding` project where they fit; each arrives with the issue that makes it usable.

| Skill            | From      | Arrives in | Purpose                                                             |
| ---------------- | --------- | ---------- | ------------------------------------------------------------------- |
| `plan-to-issues` | wedding   | #1         | Turn one milestone of this plan into GitHub issues                  |
| `verify`         | wedding   | #4         | Run every CI gate locally before a PR                               |
| `rtl-check`      | wedding   | #6         | Look at the built pages at phone and desktop width, RTL, dark mode  |
| `add-post`       | new       | #20        | Turn pasted text or a collected post and its photos into a post folder and a PR; `diff_words.py` lists every change to the original |

`new-module` is not carried over: it scaffolds Next.js and MongoDB layers this project does not have.

## 9. Privacy

- No names of other group members, in posts, commits, issues or PRs.
- Private third parties named in my own posts (such as the tour guide I recommend) are not named on the site either (decided 9 December 2026). Public figures stay: historical people, the makers of public works, and people places are named after (decided in #11).
- Lines that only made sense on Facebook at the time (an invitation to meet "in the next two weeks", hashtags) are removed; hashtags become tags (decided in #11).
- Photos are kept as they are; no per-photo review for people in them (decided 9 December 2026).
- Links I left in the comments ("link in the comments") are moved into the post text, since the site has no comments (decided 9 December 2026).
- Photo metadata (GPS, camera) is stripped when images are resized.
- The Facebook export stays outside the repository.

## 10. Open questions

- Which email address the about page shows. It is public, so it will get spam; an address kept for the site is safer than a personal one. The page was built without one (#45): set `email` in `src/berlin/site.py` and the "כתבו לי" box appears.
- The offer (decision 22): what exactly is sold and its price. Decided before the home-page slot is filled.

The site's name (#12), how I am named (#8) and the fonts and dates (M4) are decisions in §3. The intro text and the lines' intros are drafts in `src/berlin/site.py`, to be edited freely.
