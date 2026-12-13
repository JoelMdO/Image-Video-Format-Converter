import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from services.file_extension import file_extension
from services.output_path_folder import output_path_folder


logger = logging.getLogger(__name__)
local_gifsicle = Path(__file__).resolve().parents[2] / "node_modules/gifsicle/vendor/gifsicle"


@dataclass(frozen=True)
class GifOptimization:
    filename: str
    original_size: int
    output_size: int


def optimize_gif(file: FileStorage) -> GifOptimization:
    """Save a losslessly optimized GIF or an unchanged copy when no bytes are saved."""
    stream = file.stream
    if file_extension(file.filename or "") != "gif":
        raise ValueError("Choose a GIF file to optimize.")
    if stream.read(6) not in (b"GIF87a", b"GIF89a"):
        raise ValueError("The uploaded file is not a valid GIF.")
    original_size = stream.seek(0, os.SEEK_END)
    stream.seek(0)
    # Synchronize the spool's descriptor before passing it to Gifsicle as stdin.
    stream.flush()

    folder = Path(output_path_folder())
    stem = secure_filename(Path(file.filename).stem)[:200] or "image"
    with TemporaryDirectory(dir=folder) as temporary_folder:
        candidate = Path(temporary_folder) / "candidate.gif"
        with candidate.open("wb") as output:
            result = subprocess.run(
                [
                    local_gifsicle if local_gifsicle.is_file() else "gifsicle",
                    "-O3", "-Okeep-empty", "--conserve-memory", "--no-ignore-errors",
                ],
                stdin=stream,
                stdout=output,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        output_size = candidate.stat().st_size
        if result.returncode != 0 or output_size == 0:
            logger.warning("Gifsicle failed (exit status %d)", result.returncode)
            if result.returncode < 0:
                raise OSError("Gifsicle stopped before finishing.")
            raise ValueError("Gifsicle could not process this GIF.")

        if output_size >= original_size:
            stream.seek(0)
            with candidate.open("wb") as output:
                shutil.copyfileobj(stream, output)
            output_size = original_size

        # Publish the completed file atomically and leave existing downloads intact.
        for number in count(1):
            suffix = "" if number == 1 else f"-{number}"
            filename = f"{stem}-optimized{suffix}.gif"
            try:
                os.link(candidate, folder / filename)
            except FileExistsError:
                continue
            break

    logger.info("GIF optimization completed (%d to %d bytes)", original_size, output_size)
    return GifOptimization(filename, original_size, output_size)


# Changed by Codex | 2026-12-13
# Reason: Add lossless GIF optimization using the disk-backed upload stream.
# Impact: Keeps the smaller result and saves it alongside existing downloads.
