"""Read post folders into Post objects, and report mistakes in them clearly.

The format is described in docs/PLAN.md §5:

    posts/<yyyy-mm-dd>-<slug>/
        post.txt     header lines, a "---" line, then the text
        01.jpg ...   photos, shown in file-name order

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
OPTIONAL_KEYS = ("tags", "places")
REPEATABLE_KEYS = frozenset({"places"})

FOLDER_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
TRIP = re.compile(r"^\d{4}$")
PLACE = re.compile(r"^(?P<name>[^|]+)\|\s*(?P<lat>-?\d+(?:\.\d+)?)\s*,\s*(?P<lon>-?\d+(?:\.\d+)?)$")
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
class Post:
    slug: str
    title: str
    date: datetime.date
    trip: str
    tags: tuple[str, ...]
    places: tuple[Place, ...]
    paragraphs: tuple[str, ...]
    photos: tuple[Path, ...]


@dataclass(frozen=True)
class _Header:
    values: dict[str, list[tuple[int, str]]]

    def one(self, key: str) -> tuple[int, str] | None:
        found = self.values.get(key)
        return found[0] if found else None

    def all(self, key: str) -> list[tuple[int, str]]:
        return self.values.get(key, [])


def read_posts(root: Path, known_tags: Collection[str] | None = None) -> list[Post]:
    """Read every post folder under ``root``, oldest first.

    With ``known_tags``, a post using any other tag is an error.
    """
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    posts = [read_post(folder, known_tags) for folder in folders]
    seen: dict[tuple[str, str], Path] = {}
    for folder, post in zip(folders, posts, strict=True):
        key = (post.trip, post.slug)
        if key in seen:
            raise PostError(
                folder / POST_FILE,
                f"trip {post.trip} already has a post with the slug '{post.slug}' ({seen[key]})",
            )
        seen[key] = folder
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


def read_post(folder: Path, known_tags: Collection[str] | None = None) -> Post:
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
        text, path, slug=match.group(2), photos=_photos(folder), known_tags=known_tags
    )


def parse_post(
    text: str,
    path: Path,
    slug: str,
    photos: tuple[Path, ...] = (),
    known_tags: Collection[str] | None = None,
) -> Post:
    """Parse the contents of a post.txt. ``path`` is used only in error messages.

    With ``known_tags``, a tag outside it is an error.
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
    paragraphs = tuple(p.strip() for p in BLANK_LINES.split(body) if p.strip())

    return Post(
        slug=slug,
        title=title,
        date=date,
        trip=trip,
        tags=tags,
        places=places,
        paragraphs=paragraphs,
        photos=photos,
    )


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
