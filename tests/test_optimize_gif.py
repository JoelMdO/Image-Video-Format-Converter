import shutil
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageSequence

from app.main import app
from services.optimize_gif import local_gifsicle


has_gifsicle = local_gifsicle.is_file() or shutil.which("gifsicle") is not None


def animation(comment=b""):
    """Make an animation with transparency, changing frame delays, and a finite loop."""
    frames = []
    for offset in (3, 12, 21):
        frame = Image.new("P", (96, 64), 0)
        frame.putpalette([0, 0, 0, 181, 62, 159] + [0] * 762)
        ImageDraw.Draw(frame).rectangle((offset, 4, offset + 8, 18), fill=1)
        frames.append(frame)

    buffer = BytesIO()
    frames[0].save(
        buffer, "GIF", save_all=True, append_images=frames[1:],
        transparency=0, disposal=2, duration=[40, 70, 100], loop=2, optimize=False,
        comment=comment,
    )
    return buffer.getvalue()


def playback(source):
    """Compare rendered pixels, including alpha, and playback timing."""
    with Image.open(source) as gif:
        frames = [
            (frame.convert("RGBA").tobytes(), frame.info.get("duration"))
            for frame in ImageSequence.Iterator(gif)
        ]
        return gif.format, gif.size, gif.info.get("loop"), frames


class OptimizeGifTest(unittest.TestCase):
    def setUp(self):
        output = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(output)
        self.client = app.test_client()
        self.enterContext(patch("services.optimize_gif.output_path_folder", return_value=output))

    def upload(self, content, name="animation.gif"):
        return self.client.post(
            "/upload", data={"mode": "gif-optimize", "file": (BytesIO(content), name)},
        )

    def test_rejects_wrong_extension_and_mislabeled_content(self):
        for name in ("animation.png", "animation.gif"):
            with self.subTest(name=name):
                self.assertEqual(self.upload(b"not an image", name).status_code, 400)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_reports_missing_optimizer(self):
        with patch("services.optimize_gif.subprocess.run", side_effect=FileNotFoundError):
            response = self.upload(animation())
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"pnpm install", response.data)
        self.assertEqual(list(self.folder.iterdir()), [])

    @unittest.skipUnless(has_gifsicle, "Gifsicle is required for integration tests")
    def test_reduces_size_and_preserves_playback(self):
        original = animation()
        self.assertEqual(
            self.client.post("/toggle", data={"mode": "gif-optimize"}).json["mode"],
            "gif-optimize",
        )
        response = self.upload(original, "../../animation.GIF")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"GIF optimized from", response.data)
        result = self.folder / "animation-optimized.gif"
        self.assertLess(result.stat().st_size, len(original))
        self.assertEqual(playback(BytesIO(original)), playback(result))

        optimized = result.read_bytes()
        response = self.upload(optimized)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No lossless size reduction", response.data)
        self.assertEqual((self.folder / "animation-optimized-2.gif").read_bytes(), optimized)
        self.assertEqual(result.read_bytes(), optimized)

    @unittest.skipUnless(has_gifsicle, "Gifsicle is required for integration tests")
    def test_optimizes_disk_backed_upload(self):
        original = animation(comment=b"GIF test data" * 60_000)
        self.assertGreater(len(original), 512 * 1024)
        response = self.upload(original)
        self.assertEqual(response.status_code, 200)
        result = self.folder / "animation-optimized.gif"
        self.assertLess(result.stat().st_size, len(original))
        self.assertEqual(playback(BytesIO(original)), playback(result))

    @unittest.skipUnless(has_gifsicle, "Gifsicle is required for integration tests")
    def test_rejects_truncated_gif_and_cleans_temporary_output(self):
        response = self.upload(b"GIF89a")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(list(self.folder.iterdir()), [])


# Changed by Codex | 2026-12-13
# Reason: Test GIF dispatch, playback fidelity, fallback, and error handling.
# Impact: Exercises the upload route with synthetic GIFs and a temporary output folder.
