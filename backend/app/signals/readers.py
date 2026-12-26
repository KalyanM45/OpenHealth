"""Cuts a recording into pieces a model can judge, and measures each piece.

Training and serving both use this file, so a model never sees numbers that were worked out in another way.
"""

from abc import ABC, abstractmethod
from itertools import pairwise
from typing import ClassVar

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt, welch
from scipy.stats import kurtosis

from app.signals.recording import Recording

Pieces = np.ndarray  # one row per piece: first and last value


class Reader(ABC):
    rate: ClassVar[int]
    piece: ClassVar[str]  # what one piece is called
    names: ClassVar[tuple[str, ...]]

    @abstractmethod
    def read(self, recording: Recording) -> tuple[Pieces, np.ndarray]:
        """The pieces, counted in values at `rate`, and one row of measurements for each."""


def _band(values: np.ndarray, low: float, high: float, rate: int) -> np.ndarray:
    return sosfiltfilt(butter(2, [low, high], "bandpass", fs=rate, output="sos"), values)


class HeartBeats(Reader):
    """One piece per heartbeat. Every beat is compared with the usual beat of the same person."""

    rate = 180
    piece = "beat"
    BEFORE, AFTER, POINTS = 0.28, 0.42, 42
    names = (
        "gap_before", "gap_after", "gap_before_usual", "gap_after_usual", "gap_change", "height", "width", "likeness", "difference",
        *(f"shape_{i}" for i in range(POINTS)),
    )  # fmt: skip

    def peaks(self, clean: np.ndarray) -> np.ndarray:
        """Pan and Tompkins' idea: heartbeats are where the trace changes fastest."""
        steep = np.gradient(_band(clean, 5, 15, self.rate)) ** 2
        width = round(0.12 * self.rate)
        energy = np.convolve(steep, np.ones(width) / width, "same")
        # The limit follows the recording, because electrodes slip and beats change in size.
        reach = 4 * self.rate
        blocks = [np.percentile(energy[max(0, s - reach) : s + 2 * reach], 97) for s in range(0, len(energy), reach)]
        limit = np.interp(np.arange(len(energy)), np.arange(len(blocks)) * reach + reach / 2, blocks) * 0.18
        found, _ = find_peaks(energy, height=limit, distance=round(0.24 * self.rate))
        near = round(0.08 * self.rate)
        size = np.abs(clean)
        return np.unique([max(0, p - near) + int(np.argmax(size[max(0, p - near) : p + near + 1])) for p in found]).astype(int)

    def read(self, recording: Recording) -> tuple[Pieces, np.ndarray]:
        clean = _band(recording.at(self.rate).astype(np.float64), 0.5, 40, self.rate)
        before, after = round(self.BEFORE * self.rate), round(self.AFTER * self.rate)
        peaks = self.peaks(clean)
        peaks = peaks[(peaks >= before) & (peaks < len(clean) - after)]
        if len(peaks) < 5:
            return np.zeros((0, 2), int), np.zeros((0, len(self.names)))
        shapes = np.stack([clean[p - before : p + after] for p in peaks])
        shapes = shapes - np.median(shapes, axis=1, keepdims=True)
        usual = np.median(shapes, axis=0)
        scale = max(float(np.ptp(usual)), 1e-6)
        shapes, usual = shapes / scale, usual / scale

        gaps = np.diff(peaks) / self.rate
        gap_before = np.r_[gaps[0], gaps]
        gap_after = np.r_[gaps, gaps[-1]]
        typical = np.array([np.median(gaps[max(0, i - 10) : i + 10]) for i in range(len(peaks))])
        middle = slice(before - round(0.1 * self.rate), before + round(0.12 * self.rate))
        core, core_usual = shapes[:, middle], usual[middle]
        strong = np.abs(core) >= 0.35 * np.abs(core).max(axis=1, keepdims=True)
        likeness = np.array([np.corrcoef(c, core_usual)[0, 1] if np.ptp(c) > 0 else 0.0 for c in core])
        edges = np.linspace(0, shapes.shape[1], self.POINTS + 1).astype(int)
        small = np.stack([shapes[:, a:b].mean(axis=1) for a, b in pairwise(edges)], axis=1)
        measured = np.column_stack([
            gap_before, gap_after, gap_before / typical, gap_after / typical, gap_before / gap_after,
            np.ptp(core, axis=1), strong.sum(axis=1) / self.rate, likeness, np.abs(shapes - usual).mean(axis=1), small,
        ])  # fmt: skip
        return np.column_stack([peaks - round(0.1 * self.rate), peaks + round(0.14 * self.rate)]), np.nan_to_num(measured)


class BrainSeconds(Reader):
    """One piece per second, seen together with the seconds around it."""

    rate = 178
    piece = "second"
    BANDS: ClassVar[dict[str, tuple[float, float]]] = {
        "delta": (0.5, 4), "theta": (4, 8), "alpha": (8, 13), "beta": (13, 30), "gamma": (30, 60),
    }  # fmt: skip
    OWN = ("spread", "range", "line_length", "mobility", "complexity", "peakedness", *BANDS)
    names = (*OWN, *(f"{n}_around" for n in OWN))

    def read(self, recording: Recording) -> tuple[Pieces, np.ndarray]:
        values = recording.at(self.rate).astype(np.float64)
        count = len(values) // self.rate
        windows = values[: count * self.rate].reshape(count, self.rate)
        first, second = np.diff(windows, axis=1), np.diff(windows, 2, axis=1)
        spread = windows.std(axis=1) + 1e-9
        mobility = first.std(axis=1) / spread
        frequencies, power = welch(windows, self.rate, nperseg=self.rate, axis=1)
        step = float(frequencies[1])
        bands = [np.log10(power[:, (frequencies >= a) & (frequencies < b)].sum(axis=1) * step + 1e-9) for a, b in self.BANDS.values()]
        own = np.column_stack([
            np.log10(spread), np.log10(np.ptp(windows, axis=1) + 1e-9), np.log10(np.abs(first).mean(axis=1) + 1e-9), mobility,
            second.std(axis=1) / (first.std(axis=1) + 1e-9) / (mobility + 1e-9), kurtosis(windows, axis=1), *bands,
        ])  # fmt: skip
        around = np.stack([np.median(own[max(0, i - 2) : i + 3], axis=0) for i in range(count)])
        starts = np.arange(count) * self.rate
        return np.column_stack([starts, starts + self.rate]), np.nan_to_num(np.hstack([own, around]))


READERS: dict[str, Reader] = {"arrhythmia": HeartBeats(), "epilepsy": BrainSeconds()}
