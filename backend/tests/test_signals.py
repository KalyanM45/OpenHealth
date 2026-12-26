"""Recordings: reading files, finding beats and seconds, and marking the unusual ones."""

import numpy as np
import pytest

from app.core.exceptions import InvalidInputError
from app.detectors.base import _marks
from app.signals.readers import BrainSeconds, HeartBeats
from app.signals.recording import Recording, load_recording, sketch


def heart(seconds: float = 30, rate: int = 360, early: int | None = None) -> tuple[Recording, np.ndarray]:
    """A simple ECG with one beat per 0.8 seconds. Beat number `early` comes too soon."""
    beats = np.arange(0.8, seconds - 0.8, 0.8)
    if early is not None:
        beats[early] -= 0.3
    t = np.arange(int(seconds * rate)) / rate
    wave = sum(np.exp(-(((t - b) / 0.012) ** 2)) + 0.2 * np.exp(-(((t - b - 0.25) / 0.05) ** 2)) for b in beats)
    noise = np.random.default_rng(0).normal(0, 0.01, len(t))
    return Recording((wave + noise).astype(np.float32), rate), beats


def text(values: np.ndarray, first: str = "") -> bytes:
    return (first + "\n".join(f"{v:.4f}" for v in values)).encode()


@pytest.mark.parametrize("rate", [128, 250, 360])
def test_every_heartbeat_is_found_at_any_rate(rate: int) -> None:
    recording, beats = heart(rate=rate)
    pieces, measured = HeartBeats().read(recording)
    found = pieces[:, 0] / HeartBeats.rate + 0.1
    assert len(found) == len(beats)
    assert np.abs(found - beats).max() < 0.03
    assert measured.shape == (len(beats), len(HeartBeats.names))


def test_an_early_beat_has_a_short_gap_before_it_and_a_long_one_after() -> None:
    recording, _ = heart(early=10)
    _, measured = HeartBeats().read(recording)
    names = HeartBeats.names
    assert measured[10, names.index("gap_before_usual")] < 0.75
    assert measured[10, names.index("gap_after_usual")] > 1.25


def test_a_brain_recording_is_read_second_by_second() -> None:
    values = np.random.default_rng(0).normal(0, 20, 178 * 12).astype(np.float32)
    pieces, measured = BrainSeconds().read(Recording(values, 178))
    assert len(pieces) == 12
    assert measured.shape == (12, len(BrainSeconds.names))


def test_the_rate_comes_from_the_file_when_it_says_so() -> None:
    recording, _ = heart(12)
    assert load_recording([("a.csv", text(recording.values, "# 360 Hz\n"))], 250).rate == 360
    assert load_recording([("a.csv", text(recording.values))], 250).rate == 250
    rows = "time,mV\n" + "\n".join(f"{i / 200:.4f},{v:.4f}" for i, v in enumerate(recording.values))
    assert load_recording([("a.csv", rows.encode())], 360).rate == pytest.approx(200, rel=0.01)


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"", "one value per line"),
        (b"\xff\xfe\x00\x81", "not a text file"),
        (b"1\n2\nhello\n", "holds no number"),
        (b"1\n2\n3\n", "seconds long"),
        (b"1\n" * 5000, "flat line"),
        (b"1,2\n3\n", "in every line"),
    ],
)
def test_files_that_cannot_be_read_are_explained(content: bytes, reason: str) -> None:
    with pytest.raises(InvalidInputError, match=reason):
        load_recording([("a.csv", content)], 250)


def test_long_recordings_are_cut() -> None:
    values = np.random.default_rng(0).normal(size=250 * 200)
    assert load_recording([("a.csv", text(values))], 250).seconds == 120


def test_marks_that_touch_become_one() -> None:
    times = np.array([[0, 1], [1, 2], [2, 3], [3, 4]], float)
    marks = _marks(times, np.array([True, True, False, True]), np.array([0.6, 0.9, 0.1, 0.7]), ["Seizure"] * 4)
    assert [(m.start, m.end, m.score) for m in marks] == [(0, 2, 0.9), (3, 4, 0.7)]


def test_an_example_gets_a_picture() -> None:
    assert sketch(heart(12)[0])[:3] == b"\xff\xd8\xff"
