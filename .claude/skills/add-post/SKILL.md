---
name: add-post
description: Turn a travel post (pasted text, or a file from facebook-export/posts/) and its photos into a posts/<date>-<slug>/ folder, check it, and open a PR. Use when adding a new post to the site or importing one from the Facebook collection.
---

# Add a post

The site is Hebrew; everything a reader sees stays Hebrew. This skill, branch names, commits and the PR are English. The format is in `docs/PLAN.md` §5, the privacy rules in §9.

Arguments (optional): a path in `facebook-export/posts/`, or nothing for pasted text. Several posts of one trip can go in one PR: repeat steps 2–6 for each, then 7–9 once.

## 1. Gather

- **Text**: the source file's text after its `---` line, or the text the user pasted. Keep the source as it is; the diff in step 6 compares against it.
- **Date**: the Facebook posting date as a Berlin date. `posted:` in the source file is UTC, and so is the date in its file name: `2024-08-01T23:17:30Z` is 2 August in Berlin. For a new post, ask.
- **Trip**: the year of the trip the post belongs to. A post written after coming home still belongs to that trip.
- **Photos**: for a collected post, `facebook-export/photos/<post id>/` in the order of its `.ids` file (already numbered). Otherwise the paths the user gives, in the order they give.
- **Notes**: the source file's `note:`, `link:` and `decision:` lines say what to change. A `decision:` is already agreed; do not ask again.

## 2. Propose, then wait

Show the user, in Hebrew where the reader will see it:

- **Title**: short, Hebrew, says what the place or tip is. Facebook posts have none; write one from the text.
- **Slug**: lower-case Latin letters, digits and hyphens, from the place's own name where there is one (`boros`, `haus-der-liebe`, `kw-fotografiska`). Must not repeat a slug already used by any post: the slug is the article's address.
- **Trip** and **date**.
- **Line**: the main line, one of the keys of `lines` in `src/berlin/site.py` (`start`, `jewish`, `nature`, `art`, `walks`), and optionally `also`, other lines it appears in. Never a line for food (decision 17).
- **Kind**: מקום, מסלול, מדריך or טיפ.
- **Area**: the neighbourhood, or כל העיר; optional.
- **Lead**: one Hebrew sentence for under the title and on cards. Write it from the text; do not add facts that are not there.
- **Facts**: the "in short" box, as `label | value` pairs (משך, מתחילים, מחיר…), only what the text says or the user gives; optional.
- **Checked**: the year and month the details were last checked, `YYYY-MM`. Ask; for a post written now it is this month.
- **Cover**: the photo for cards and link previews, if not the first.
- **Tags**: 2–4 Hebrew tags. Reuse tags already on the site before inventing new ones: they are the keys of `tags` in `src/berlin/site.py`. A new tag also needs a Latin address name there (`"אגמים": "lakes"`): propose it with the tag.
- **Headings**: in a longer article, where a `## ` heading would help (in a מסלול, one per stop). Headings are added text: list each one.
- **Every change** you intend to make to the text (step 3), each with its reason.

Write nothing until the user approves. Change what they correct.

## 3. Edit the text, and only this

- **Links from comments**: "link in the comments", "לינק בתגובות", "המייל בתגובות" become `[Hebrew label](target)` at that spot. Take the address from the source file's `link:` line; never guess one.
- **Links to other posts**: when the text points to an earlier post ("באחד הפוסטים הקודמים", "בשנה שעברה המלצתי"), link it as `[label](<trip>/<slug>)` if that post is on the site. If it is not on the site yet, leave the text and say so.
- **Facebook-only lines** go: invitations to meet "in the next two weeks", "write in the comments", tagging people, hashtags. A hashtag's subject becomes a tag.
- **People**: no other group members, ever. Private third parties (a guide, a host, a shop owner by name) are removed with the sentence around them reworded as little as possible. Public figures stay: historical people, makers of public works, people a place is named after. If unsure, ask.
- **Typos**: fix only clear misspellings, mostly of place names (`fotogafiska` → `Fotografiska`, `hachesche höfe` → `Hackesche Höfe`), and a hyphen between a Hebrew prefix and a digit or Latin word (`מ1922` → `מ-1922`). Do not rewrite the style, the slang or the punctuation; it is the user's voice.
- **Paragraphs**: each line of a Facebook post is a paragraph, so put a blank line between lines.

## 4. Write the folder

```
posts/<yyyy-mm-dd>-<slug>/
  post.txt
  01.jpg 02.jpg …
```

`post.txt`:

```
title: <Hebrew title>
date: <yyyy-mm-dd>
trip: <year>
line: <start|jewish|nature|art|walks>
also: <line>, <line>
kind: <מקום|מסלול|מדריך|טיפ>
area: <neighbourhood>
lead: <one sentence>
fact: <label> | <value>
checked: <yyyy-mm>
cover: <photo file name>
tags: <tag>, <tag>
---
<text>
```

`also`, `area`, `fact` (repeat the line for each fact) and `cover` are optional; leave out a line rather than leave it empty. A line of the text that starts with `## ` is a heading.

`places:` is optional; add one only with coordinates you have checked, never from memory.

For an approved new tag, add its line to `tags` in `src/berlin/site.py`; the build stops on a tag that is not there.

Copy photos with `cp` as `01.jpg`, `02.jpg`, … Do not resize them; the build does. Never add a photo the user has not given or approved.

## 5. Build

`uv run build`. A broken post stops the build with `file:line: message`; fix the post, not the parser. A link to a post that does not exist fails here too.

## 6. Diff against the source

```bash
python3 -I .claude/skills/add-post/diff_words.py <source file or pasted-text file> posts/<folder>/post.txt
```

Every line of output must be a change you listed in step 2. Anything else is an accident: undo it. For pasted text, save the paste to the scratchpad first and diff against that.

## 7. Check

- `/verify`
- `/rtl-check` on each new post page and on its trip page: German and English names, addresses, links and photos.

## 8. Branch, commit, PR

- Branch `feature/post-<slug>` for one post, `feature/<trip>-posts` for several, from an up-to-date `main` (CLAUDE.md branch names). When the work is for an issue, add `Fixes #n`.
- Commit `[FEAT] Add the <place> post` (or `Add the <trip> posts`), with `Fixes #n` when there is an issue.
- PR body: a table of folder, Hebrew title and photo count; then every change to the original text from step 6, grouped by post; then how it was tested.

## 9. Report

The PR link, the posts with their titles, and anything left for the user to decide (a reference to a post not on the site, a name you were unsure about).

## Never

- Commit anything from `facebook-export/` other than the photos of the post being added, and never the source text file itself.
- Invent a link, a date, coordinates or a fact that is not in the source.
- Add another group member's name, comment or post.
