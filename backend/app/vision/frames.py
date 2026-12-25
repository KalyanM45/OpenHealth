"""Turns an upload (video, ZIP or set of slices, multi-page TIFF) into an ordered list of frames."""

import io
import re
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import cv2
import numpy as np
from PIL import Image, ImageSequence, UnidentifiedImageError

from app.core.exceptions import InvalidInputError

VIDEO = {".mp4", ".mov", ".avi", ".webm", ".mkv", ".m4v"}
IMAGE = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"}
MAX_UNPACKED_BYTES = 600 * 1024 * 1024
MAX_PIXELS = 4096 * 4096


@dataclass(frozen=True)
class FrameStack:
    frames: list[np.ndarray]  # uint8 grayscale, all the same size
    step: int  # every n-th source frame was kept

    @property
    def size(self) -> tuple[int, int]:
        h, w = self.frames[0].shape[:2]
        return w, h


def natural_key(name: str) -> list[object]:
    """slice_2 before slice_10."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def _pages(name: str, data: bytes) -> list[np.ndarray]:
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise InvalidInputError(f"{name} is larger than 4096 x 4096 pixels")
            return [_gray(page) for page in ImageSequence.Iterator(image)]
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise InvalidInputError(f"{name} is not a readable image") from exc


def _gray(page: Image.Image) -> np.ndarray:
    if page.mode.startswith(("I", "F")):  # 16-bit and float scans: stretch to 8 bits
        values = np.asarray(page, dtype=np.float32)
        low, high = np.percentile(values, [0.5, 99.5])
        return (np.clip((values - low) / max(high - low, 1e-6), 0, 1) * 255).astype(np.uint8)
    return np.asarray(page.convert("L"))


def _unzip(data: bytes) -> list[tuple[str, bytes]]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise InvalidInputError("The ZIP file is damaged") from exc
    with archive:
        members = [
            m
            for m in archive.infolist()
            if not m.is_dir() and PurePosixPath(m.filename).suffix.lower() in IMAGE and "__MACOSX" not in m.filename
        ]
        if sum(m.file_size for m in members) > MAX_UNPACKED_BYTES:
            raise InvalidInputError("The ZIP file unpacks to more than 600 MB")
        try:
            return [(m.filename, archive.read(m)) for m in members]
        except (RuntimeError, zipfile.BadZipFile, NotImplementedError) as exc:
            raise InvalidInputError("The ZIP file is encrypted or damaged") from exc


def _video(name: str, data: bytes, max_frames: int) -> tuple[list[np.ndarray], int]:
    # OpenCV only reads video from a path. The name on disk is ours, never the uploader's.
    with tempfile.TemporaryDirectory(prefix="openhealth-") as folder:
        path = Path(folder) / f"upload{PurePosixPath(name).suffix.lower()}"
        path.write_bytes(data)
        capture = cv2.VideoCapture(str(path))
        try:
            total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            step = max(1, -(-total // max_frames))
            frames: list[np.ndarray] = []
            index = 0
            while len(frames) < max_frames and capture.grab():
                if index % step == 0:
                    ok, image = capture.retrieve()
                    if ok:
                        frames.append(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
                index += 1
        finally:
            capture.release()
    if not frames:
        raise InvalidInputError(f"{name} could not be decoded as a video")
    return frames, step


def load_frames(files: list[tuple[str, bytes]], max_frames: int) -> FrameStack:
    """`files` holds (file name, content). Slices are put in natural file-name order."""
    if not files:
        raise InvalidInputError("No files were uploaded")
    first = PurePosixPath(files[0][0]).suffix.lower()
    step = 1
    if first in VIDEO:
        if len(files) > 1:
            raise InvalidInputError("Upload one video at a time")
        frames, step = _video(files[0][0], files[0][1], max_frames)
    else:
        if first == ".zip":
            if len(files) > 1:
                raise InvalidInputError("Upload one ZIP file at a time")
            files = _unzip(files[0][1])
        images = [f for f in files if PurePosixPath(f[0]).suffix.lower() in IMAGE]
        if not images:
            raise InvalidInputError("No images found. Use a video, a ZIP of slices, or PNG, JPG or TIFF slices")
        frames = []
        for name, data in sorted(images, key=lambda f: natural_key(f[0])):
            frames += _pages(name, data)
        step = max(1, -(-len(frames) // max_frames))
        frames = frames[::step]
    if min(frames[0].shape[:2]) < 32:
        raise InvalidInputError("Frames are smaller than 32 x 32 pixels")
    h, w = frames[0].shape[:2]
    if any(f.shape[:2] != (h, w) for f in frames):
        raise InvalidInputError("The slices have different sizes. Upload one scan series at a time")
    return FrameStack(frames, step)


def describe(stack: FrameStack) -> dict[str, float]:
    """Image statistics that are compared with training data to notice unfamiliar scans."""
    volume = np.stack([cv2.resize(f, (64, 64), interpolation=cv2.INTER_AREA) for f in stack.frames]).astype(np.float32) / 255
    return {
        "brightness": round(float(volume.mean()), 5),
        "contrast": round(float(volume.std()), 5),
        "filled": round(float((volume > 0.05).mean()), 5),
    }
