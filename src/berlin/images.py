"""Resize post photos for the web with Pillow.

Each photo is turned upright from its EXIF orientation, then saved as JPEG at
800px and 1600px wide (never wider than the original) with no metadata, so GPS
position and camera details never reach the site (docs/PLAN.md §9).

Resized files are kept in a cache keyed by the photo's content, so an unchanged
photo is not processed again on the next build.
"""

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

WIDTHS = (800, 1600)
QUALITY = 82
# Change this when the output settings change, so cached files are made again.
VERSION = "1"


@dataclass(frozen=True)
class Size:
    file: str
    width: int
    height: int


@dataclass(frozen=True)
class Photo:
    """A photo as written to the site: its sizes, smallest first."""

    sizes: tuple[Size, ...]

    @property
    def largest(self) -> Size:
        return self.sizes[-1]


def process_photo(source: Path, output: Path, stem: str, cache: Path) -> Photo:
    """Write the sizes of ``source`` into ``output`` as ``<stem>-<width>.jpg``."""
    key = hashlib.sha256(source.read_bytes()).hexdigest()[:20]
    output.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)

    cached = _cached_sizes(cache, key)
    if cached is None:
        cached = _resize(source, cache, key)

    sizes = []
    for path, width, height in cached:
        name = f"{stem}-{width}.jpg"
        shutil.copyfile(path, output / name)
        sizes.append(Size(name, width, height))
    return Photo(tuple(sizes))


def _target_widths(original: int) -> list[int]:
    return sorted({min(width, original) for width in WIDTHS})


def _cache_path(cache: Path, key: str, width: int) -> Path:
    return cache / f"{key}-v{VERSION}-{width}.jpg"


def _cached_sizes(cache: Path, key: str) -> list[tuple[Path, int, int]] | None:
    index = cache / f"{key}-v{VERSION}.txt"
    if not index.is_file():
        return None
    sizes = []
    for line in index.read_text(encoding="utf-8").split():
        width, height = (int(n) for n in line.split("x"))
        path = _cache_path(cache, key, width)
        if not path.is_file():
            return None
        sizes.append((path, width, height))
    return sizes


def _resize(source: Path, cache: Path, key: str) -> list[tuple[Path, int, int]]:
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened)
        icc = opened.info.get("icc_profile")
    image = _flatten(image)
    image.info = {}  # drop comments and any other metadata carried in info

    sizes = []
    for width in _target_widths(image.width):
        height = round(image.height * width / image.width)
        resized = (
            image
            if width == image.width
            else image.resize((width, height), Image.Resampling.LANCZOS)
        )
        path = _cache_path(cache, key, width)
        # No exif= argument: Pillow writes no EXIF, so GPS and camera data are dropped.
        options: dict[str, object] = {"quality": QUALITY, "optimize": True, "progressive": True}
        if icc:
            options["icc_profile"] = icc
        resized.save(path, "JPEG", **options)
        sizes.append((path, width, height))

    index = cache / f"{key}-v{VERSION}.txt"
    index.write_text(" ".join(f"{w}x{h}" for _, w, h in sizes), encoding="utf-8")
    return sizes


def _flatten(image: Image.Image) -> Image.Image:
    """JPEG has no transparency: put transparent images on white."""
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
