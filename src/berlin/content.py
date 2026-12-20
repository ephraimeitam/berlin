"""Read post folders into Post objects, and report mistakes in them clearly.

The format is described in docs/PLAN.md §5:

    posts/<yyyy-mm-dd>-<slug>/
        post.txt     header lines, a "---" line, then the text
        01.jpg ...   photos, shown in file-name order

A line of the text that starts with "## " is a heading; in a post's paragraphs it
is a paragraph of its own, still starting with "## " (see ``is_heading``).

In the text, web and email addresses become links by themselves, and
[label](target) makes a link with its own label. The target is a web address,
a mailto: address, or another post as <trip>/<slug>, e.g. 2024/haus-der-liebe.
"""

import datetime
import re
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

POST_FILE = "post.txt"
SEPARATOR = "---"
PHOTO_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp"})

REQUIRED_KEYS = ("title", "date", "trip")
OPTIONAL_KEYS = (
    "tags",
    "places",
    "line",
    "also",
    "kind",
    "area",
    "lead",
    "fact",
    "checked",
    "cover",
)
REPEATABLE_KEYS = frozenset({"places", "fact"})
HEADING_MARK = "## "

FOLDER_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
TRIP = re.compile(r"^\d{4}$")
PLACE = re.compile(r"^(?P<name>[^|]+)\|\s*(?P<lat>-?\d+(?:\.\d+)?)\s*,\s*(?P<lon>-?\d+(?:\.\d+)?)$")
CHECKED = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")
BLANK_LINES = re.compile(r"\n\s*\n")
LABELLED_LINK = re.compile(r"\[(?P<label>[^\]\n]+)\]\((?P<target>[^)\s]*)\)")
INTERNAL_TARGET = re.compile(r"^(?P<trip>\d{4})/(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)$")
EXTERNAL_TARGET = re.compile(r"^(?:https?://\S+|mailto:\S+@\S+)$")


class PostError(Exception):
    """A mistake in a post, with the file and, where known, the line."""

    def __init__(self, path: Path, message: str, line: int | None = None) -> None:
        self.path = path
        self.line = line
        self.message = message
        where = f"{path}:{line}" if line is not None else str(path)
        super().__init__(f"{where}: {message}")


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Fact:
    """One line of an article's "in short" box: a label and its value."""

    label: str
    value: str


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    date: datetime.date
    trip: str
    tags: tuple[str, ...]
    places: tuple[Place, ...]
    paragraphs: tuple[str, ...]
    photos: tuple[Path, ...]
    line: str | None = None
    also: tuple[str, ...] = ()
    kind: str | None = None
    area: str | None = None
    lead: str | None = None
    facts: tuple[Fact, ...] = ()
    checked: str | None = None
    cover: str | None = None


def is_heading(paragraph: str) -> bool:
    """Whether a paragraph of ``Post.paragraphs`` is a "## " heading."""
    return paragraph.startswith(HEADING_MARK)


@dataclass(frozen=True)
class _Header:
    values: dict[str, list[tuple[int, str]]]

    def one(self, key: str) -> tuple[int, str] | None:
        found = self.values.get(key)
        return found[0] if found else None

    def all(self, key: str) -> list[tuple[int, str]]:
        return self.values.get(key, [])


def read_posts(
    root: Path,
    known_tags: Collection[str] | None = None,
    known_lines: Collection[str] | None = None,
    known_kinds: Collection[str] | None = None,
) -> list[Post]:
    """Read every post folder under ``root``, oldest first.

    With ``known_tags``, ``known_lines`` or ``known_kinds``, a post using any other
    tag, line or kind is an error. A slug is used by one post only: it is the
    article's address.
    """
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    posts = [read_post(folder, known_tags, known_lines, known_kinds) for folder in folders]
    seen: dict[tuple[str, str], Path] = {}
    slugs: dict[str, Path] = {}
    for folder, post in zip(folders, posts, strict=True):
        if post.slug in slugs:
            raise PostError(
                folder / POST_FILE,
                f"the slug '{post.slug}' is already used by another post ({slugs[post.slug]})",
            )
        slugs[post.slug] = folder
        seen[(post.trip, post.slug)] = folder
    for folder, post in zip(folders, posts, strict=True):
        for trip, slug in internal_links(post):
            if (trip, slug) not in seen:
                raise PostError(
                    folder / POST_FILE, f"link to a post that does not exist: {trip}/{slug}"
                )
    return sorted(posts, key=lambda p: (p.date, p.slug))


def internal_links(post: Post) -> list[tuple[str, str]]:
    """The (trip, slug) of every other post this post links to."""
    found = []
    for paragraph in post.paragraphs:
        for match in LABELLED_LINK.finditer(paragraph):
            internal = INTERNAL_TARGET.match(match["target"])
            if internal:
                found.append((internal["trip"], internal["slug"]))
    return found


def read_post(
    folder: Path,
    known_tags: Collection[str] | None = None,
    known_lines: Collection[str] | None = None,
    known_kinds: Collection[str] | None = None,
) -> Post:
    """Read one post folder."""
    path = folder / POST_FILE
    match = FOLDER_NAME.match(folder.name)
    if not match:
        raise PostError(
            folder,
            "folder name must be <yyyy-mm-dd>-<slug>, with a lower-case slug "
            "of letters, digits and hyphens",
        )
    if not path.is_file():
        raise PostError(path, "missing")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise PostError(path, f"not UTF-8 text ({error.reason})") from error
    return parse_post(
        text,
        path,
        slug=match.group(2),
        photos=_photos(folder),
        known_tags=known_tags,
        known_lines=known_lines,
        known_kinds=known_kinds,
    )


def parse_post(
    text: str,
    path: Path,
    slug: str,
    photos: tuple[Path, ...] = (),
    known_tags: Collection[str] | None = None,
    known_lines: Collection[str] | None = None,
    known_kinds: Collection[str] | None = None,
) -> Post:
    """Parse the contents of a post.txt. ``path`` is used only in error messages.

    With ``known_tags``, a tag outside it is an error; likewise a line (``line`` and
    ``also``) outside ``known_lines`` and a ``kind`` outside ``known_kinds``.
    """
    lines = text.removeprefix("﻿").splitlines()
    header, body_start = _read_header(lines, path)

    title = _required(header, "title", path)
    date_line, date_text = _required_with_line(header, "date", path)
    try:
        date = datetime.date.fromisoformat(date_text)
    except ValueError:
        raise PostError(path, f"date must be yyyy-mm-dd, got '{date_text}'", date_line) from None
    trip_line, trip = _required_with_line(header, "trip", path)
    if not TRIP.match(trip):
        raise PostError(path, f"trip must be a year such as 2024, got '{trip}'", trip_line)

    tags_entry = header.one("tags")
    tags = tuple(t.strip() for t in tags_entry[1].split(",") if t.strip()) if tags_entry else ()
    if tags_entry and known_tags is not None:
        for tag in tags:
            if tag not in known_tags:
                raise PostError(
                    path,
                    f"unknown tag '{tag}': add it with its address name to the tags "
                    "in src/berlin/site.py",
                    tags_entry[0],
                )
    places = tuple(_place(value, path, line) for line, value in header.all("places"))

    line = _optional(header, "line", path)
    if line and known_lines is not None and line[1] not in known_lines:
        raise PostError(path, _unknown("line", line[1], known_lines), line[0])
    also_entry = _optional(header, "also", path)
    also = tuple(n.strip() for n in also_entry[1].split(",") if n.strip()) if also_entry else ()
    if also_entry:
        _check_also(also, also_entry[0], line, known_lines, path)
    kind = _optional(header, "kind", path)
    if kind and known_kinds is not None and kind[1] not in known_kinds:
        raise PostError(path, _unknown("kind", kind[1], known_kinds), kind[0])
    area = _optional(header, "area", path)
    lead = _optional(header, "lead", path)
    facts = tuple(_fact(value, path, number) for number, value in header.all("fact"))
    checked = _optional(header, "checked", path)
    if checked and not CHECKED.match(checked[1]):
        raise PostError(
            path,
            f"checked must be a year and month such as 2026-07, got '{checked[1]}'",
            checked[0],
        )
    cover = _optional(header, "cover", path)
    if cover and cover[1] not in {photo.name for photo in photos}:
        raise PostError(path, f"cover '{cover[1]}' is not a photo in the post's folder", cover[0])

    for index in range(body_start, len(lines)):
        for match in LABELLED_LINK.finditer(lines[index]):
            target = match["target"]
            if not (INTERNAL_TARGET.match(target) or EXTERNAL_TARGET.match(target)):
                raise PostError(
                    path,
                    f"link target must be a web address, mailto: or <trip>/<slug>, got '{target}'",
                    index + 1,
                )

    body = "\n".join(line.rstrip() for line in lines[body_start:]).strip()
    if not body:
        raise PostError(path, "the post has no text after the --- line", len(lines))
    paragraphs = _paragraphs(body)

    return Post(
        slug=slug,
        title=title,
        date=date,
        trip=trip,
        tags=tags,
        places=places,
        paragraphs=paragraphs,
        photos=photos,
        line=line[1] if line else None,
        also=also,
        kind=kind[1] if kind else None,
        area=area[1] if area else None,
        lead=lead[1] if lead else None,
        facts=facts,
        checked=checked[1] if checked else None,
        cover=cover[1] if cover else None,
    )


def _paragraphs(body: str) -> tuple[str, ...]:
    """Split the text at blank lines, and make each "## " line a paragraph of its own."""
    paragraphs: list[str] = []
    for block in BLANK_LINES.split(body):
        current: list[str] = []
        for text_line in block.strip().split("\n"):
            if text_line.startswith(HEADING_MARK):
                if current:
                    paragraphs.append("\n".join(current))
                    current = []
                paragraphs.append(text_line.strip())
            elif text_line.strip() or current:
                current.append(text_line)
        if current:
            paragraphs.append("\n".join(current).strip())
    return tuple(paragraphs)


def _optional(header: _Header, key: str, path: Path) -> tuple[int, str] | None:
    """The line number and value of an optional key; an empty value is a mistake."""
    entry = header.one(key)
    if entry is not None and not entry[1]:
        raise PostError(path, f"'{key}' is empty: give it a value or remove the line", entry[0])
    return entry


def _unknown(key: str, value: str, known: Collection[str]) -> str:
    return f"unknown {key} '{value}' (known: {', '.join(sorted(known))})"


def _check_also(
    also: tuple[str, ...],
    number: int,
    line: tuple[int, str] | None,
    known_lines: Collection[str] | None,
    path: Path,
) -> None:
    if line is None:
        raise PostError(path, "'also' needs a 'line': the article's main line", number)
    for name in also:
        if known_lines is not None and name not in known_lines:
            raise PostError(path, _unknown("line", name, known_lines), number)
        if name == line[1]:
            raise PostError(path, f"'also' repeats the main line '{name}'", number)
    if len(set(also)) != len(also):
        raise PostError(path, "'also' lists a line more than once", number)


def _fact(value: str, path: Path, number: int) -> Fact:
    label, bar, text = value.partition("|")
    if not (bar and label.strip() and text.strip()):
        raise PostError(path, f"fact must be 'label | value', got '{value}'", number)
    return Fact(label.strip(), text.strip())


def _read_header(lines: list[str], path: Path) -> tuple[_Header, int]:
    values: dict[str, list[tuple[int, str]]] = {}
    for index, raw in enumerate(lines):
        number = index + 1
        line = raw.strip()
        if line == SEPARATOR:
            return _Header(values), index + 1
        if not line:
            continue
        key, colon, value = line.partition(":")
        key = key.strip().lower()
        if not colon:
            raise PostError(path, f"expected 'key: value' or '{SEPARATOR}', got '{line}'", number)
        if key not in REQUIRED_KEYS and key not in OPTIONAL_KEYS:
            known = ", ".join(REQUIRED_KEYS + OPTIONAL_KEYS)
            raise PostError(path, f"unknown key '{key}' (known: {known})", number)
        if key in values and key not in REPEATABLE_KEYS:
            raise PostError(path, f"'{key}' appears more than once", number)
        values.setdefault(key, []).append((number, value.strip()))
    raise PostError(path, f"no '{SEPARATOR}' line between the header and the text", len(lines))


def _required_with_line(header: _Header, key: str, path: Path) -> tuple[int, str]:
    entry = header.one(key)
    if entry is None or not entry[1]:
        line = entry[0] if entry else None
        raise PostError(path, f"'{key}' is required", line)
    return entry


def _required(header: _Header, key: str, path: Path) -> str:
    return _required_with_line(header, key, path)[1]


def _place(value: str, path: Path, line: int) -> Place:
    match = PLACE.match(value)
    if not match:
        raise PostError(path, f"places must be 'name | lat, lon', got '{value}'", line)
    lat, lon = float(match["lat"]), float(match["lon"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise PostError(path, f"coordinates out of range: {lat}, {lon}", line)
    return Place(name=match["name"].strip(), lat=lat, lon=lon)


def _photos(folder: Path) -> tuple[Path, ...]:
    return tuple(
        sorted(
            (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PHOTO_SUFFIXES),
            key=lambda p: p.name,
        )
    )
