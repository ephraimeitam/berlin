import tempfile
import unittest
from pathlib import Path

from PIL import Image

from berlin.images import process_photo

ORIENTATION = 0x0112
GPS_IFD = 0x8825
MAKE = 0x010F


def save_photo(
    path: Path, size: tuple[int, int], orientation: int | None = None, gps: bool = False
) -> None:
    image = Image.new("RGB", size, "red")
    # Mark the top left corner, to see where it ends up after rotation.
    image.paste((0, 0, 255), (0, 0, size[0] // 4, size[1] // 4))
    exif = Image.Exif()
    exif[MAKE] = "TestCam"
    if orientation:
        exif[ORIENTATION] = orientation
    if gps:
        exif.get_ifd(GPS_IFD).update({1: "N", 2: (52.0, 28.0, 23.0)})
    image.save(path, "JPEG", exif=exif.tobytes(), comment=b"taken by TestCam")


class ProcessPhotoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.source = base / "photo.jpg"
        self.output = base / "site" / "2024" / "post"
        self.cache = base / "cache"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def process(self) -> list[tuple[str, int, int]]:
        photo = process_photo(self.source, self.output, "01", self.cache)
        return [(s.file, s.width, s.height) for s in photo.sizes]

    def test_makes_800_and_1600_wide_versions(self) -> None:
        save_photo(self.source, (3000, 2000))

        sizes = self.process()

        self.assertEqual(sizes, [("01-800.jpg", 800, 533), ("01-1600.jpg", 1600, 1067)])
        for file, width, height in sizes:
            with Image.open(self.output / file) as image:
                self.assertEqual(image.size, (width, height))
                self.assertEqual(image.format, "JPEG")

    def test_never_upscales(self) -> None:
        save_photo(self.source, (1200, 900))

        self.assertEqual(self.process(), [("01-800.jpg", 800, 600), ("01-1200.jpg", 1200, 900)])

    def test_a_small_photo_has_one_size(self) -> None:
        save_photo(self.source, (600, 400))

        self.assertEqual(self.process(), [("01-600.jpg", 600, 400)])

    def test_strips_gps_camera_and_comments(self) -> None:
        save_photo(self.source, (2000, 1500), gps=True)
        with Image.open(self.source) as original:
            self.assertIn(GPS_IFD, original.getexif())

        for file, _, _ in self.process():
            with Image.open(self.output / file) as image:
                self.assertEqual(dict(image.getexif()), {})
                self.assertNotIn("exif", image.info)
                self.assertNotIn("comment", image.info)
            self.assertNotIn(b"TestCam", (self.output / file).read_bytes())

    def test_applies_the_orientation(self) -> None:
        # Orientation 6: the camera was turned; the stored image must be rotated 90° clockwise.
        save_photo(self.source, (2000, 1000), orientation=6)

        sizes = self.process()

        self.assertEqual(sizes[0][1:], (800, 1600))
        with Image.open(self.output / "01-800.jpg") as image:
            pixel = image.convert("RGB").getpixel((image.width - 5, 5))
        assert isinstance(pixel, tuple)
        self.assertGreater(pixel[2], 200, "the marked corner should now be at the top right")
        self.assertLess(pixel[0], 60)

    def test_puts_transparent_images_on_white(self) -> None:
        self.source = self.source.with_suffix(".png")
        Image.new("RGBA", (1000, 500), (0, 0, 0, 0)).save(self.source)

        self.process()

        with Image.open(self.output / "01-800.jpg") as image:
            self.assertEqual(image.convert("RGB").getpixel((10, 10)), (255, 255, 255))

    def test_an_unchanged_photo_is_not_processed_again(self) -> None:
        save_photo(self.source, (3000, 2000))
        self.process()
        cached = sorted(self.cache.iterdir())
        stamps = [p.stat().st_mtime_ns for p in cached]

        second = process_photo(self.source, self.output.parent / "again", "01", self.cache)

        self.assertEqual([p.stat().st_mtime_ns for p in sorted(self.cache.iterdir())], stamps)
        self.assertTrue((self.output.parent / "again" / "01-1600.jpg").is_file())
        self.assertEqual(second.largest.width, 1600)

    def test_a_changed_photo_is_processed_again(self) -> None:
        save_photo(self.source, (3000, 2000))
        self.process()

        save_photo(self.source, (1000, 1000))

        self.assertEqual(self.process(), [("01-800.jpg", 800, 800), ("01-1000.jpg", 1000, 1000)])


if __name__ == "__main__":
    unittest.main()
