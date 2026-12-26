"""A recording of one channel over time, such as a heart or brain trace, read from a plain text file."""

import io
import re
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import resample_poly

from app.core.exceptions import InvalidInputError

SHORTEST, LONGEST = 10.0, 120.0  # seconds
SHOWN_RATE = 125  # points per second that the screen gets
NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
RATE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:hz|samples per second)", re.IGNORECASE)


@dataclass(frozen=True)
class Recording:
    values: np.ndarray
    rate: float  # values per second

    @property
    def seconds(self) -> float:
        return len(self.values) / self.rate

    def at(self, rate: int) -> np.ndarray:
        """The same trace with another number of values per second."""
        if abs(self.rate - rate) < 1e-6:
            return self.values
        have = round(self.rate * 100)
        common = int(np.gcd(have, rate * 100))
        return resample_poly(self.values, rate * 100 // common, have // common)


def load_recording(files: list[tuple[str, bytes]], usual_rate: float) -> Recording:
    """One value per line, or time and value. Without a time column or a line such as "360 Hz", `usual_rate` applies."""
    if len(files) != 1:
        raise InvalidInputError("Upload one recording at a time")
    try:
        lines = files[0][1].decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        raise InvalidInputError("This is not a text file. Upload the recording as CSV or TXT") from None
    rate, rows = usual_rate, []
    for line in lines:
        text = line.strip()
        if not text:
            continue
        cells = [c for c in re.split(r"[,;\t ]+", text) if c]
        if all(NUMBER.fullmatch(c) for c in cells):
            rows.append([float(c) for c in cells[:2]])
        elif rows:
            raise InvalidInputError(f"This line holds no number: “{text[:40]}”")
        elif found := RATE.search(text):
            rate = float(found[1])
    if len({len(r) for r in rows}) != 1:
        raise InvalidInputError("The file needs one value per line, or time and value, in every line")
    table = np.array(rows, dtype=np.float64)
    if table.shape[1] == 2:
        steps = np.diff(table[:, 0])
        if not len(steps) or steps.min() <= 0:
            raise InvalidInputError("The first column should be the time and grow from line to line")
        step = float(np.median(steps))
        # Whole numbers count the values. Anything smaller is time in seconds.
        rate = 1 / step if step < 0.5 else rate
    values = table[:, -1]
    if not 50 <= rate <= 2000:
        raise InvalidInputError(f"{rate:g} values per second cannot be read. It takes 50 to 2,000")
    if len(values) / rate < SHORTEST:
        raise InvalidInputError(f"The recording is {len(values) / rate:.0f} seconds long. It takes at least {SHORTEST:.0f}")
    values = values[: int(LONGEST * rate)]
    if not np.isfinite(values).all() or np.ptp(values) < 1e-9:
        raise InvalidInputError("The recording is a flat line")
    return Recording(values.astype(np.float32), rate)


def sketch(recording: Recording, size: int = 256, seconds: float = 3.0) -> bytes:
    """The first seconds as a small square picture, light on dark."""
    points = recording.at(SHOWN_RATE)[: int(seconds * SHOWN_RATE)].astype(np.float64)
    points = points - np.median(points)
    points = np.clip(points / max(float(np.percentile(np.abs(points), 99.5)), 1e-9), -1.15, 1.15)
    big = size * 3  # drawn large and shrunk, for smooth lines
    picture = Image.new("RGB", (big, big), "#05090c")
    x = np.linspace(0, big, len(points))
    y = big * (0.5 - points * 0.34)
    ImageDraw.Draw(picture).line(list(zip(x.tolist(), y.tolist(), strict=True)), fill="#2ff0bd", width=7, joint="curve")
    out = io.BytesIO()
    picture.resize((size, size), Image.Resampling.LANCZOS).save(out, "JPEG", quality=88)
    return out.getvalue()
