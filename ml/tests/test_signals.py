"""Reading heart databases, and labels that must land on the right beat."""

import numpy as np
from app.signals.recording import Recording

from openhealth_ml.signals import SIGNALS, UNSURE, HeartRhythm, Stretch, beat_marks, first_lead
from openhealth_ml.vision import read_nifti


def test_two_channels_in_three_bytes() -> None:
    # 1 and 2 in the first group, -1 and 0 in the second.
    assert first_lead(bytes([1, 0x00, 2, 0xFF, 0x0F, 0])).tolist() == [1, -1]


def test_beats_are_read_and_notes_are_skipped() -> None:
    def word(code: int, step: int) -> bytes:
        return ((code << 10) | step).to_bytes(2, "little")

    blob = word(1, 100) + word(63, 3) + b"abc\0" + word(5, 50) + word(28, 10) + word(9, 5) + word(0, 0)
    assert beat_marks(blob) == [(100, "N"), (150, "V"), (165, "S")]


def test_a_label_goes_to_the_nearest_beat_and_missed_ones_are_counted() -> None:
    truth = np.array([1.0, 2.0, 3.0]), np.array([0, 2, 1])
    stretch = Stretch("a", "a-0", "train", Recording(np.zeros(3600, np.float32), 360), truth)
    pieces = np.array([[int(0.92 * 180), 0], [int(1.9 * 180), 0], [int(6 * 180), 0]])
    kinds, missed = HeartRhythm().judge(stretch, pieces, 180)
    assert kinds.tolist() == [0, 2, UNSURE]
    assert missed == 1


def test_every_source_flags_something_and_clears_something() -> None:
    for source in SIGNALS.values():
        assert not source.kinds[0].flagged
        assert any(k.flagged for k in source.kinds)


def test_a_scan_file_keeps_its_shape_and_scale() -> None:
    header = bytearray(352)
    header[40:56] = np.array([3, 2, 3, 2, 1, 1, 1, 1], "<i2").tobytes()
    header[70:72] = np.array([4], "<i2").tobytes()
    header[108:120] = np.array([352, 2, 1], "<f4").tobytes()
    volume = read_nifti(bytes(header) + np.arange(12, dtype="<i2").tobytes())
    assert volume.shape == (2, 3, 2)
    assert volume[1, 0, 0] == 3 and volume[0, 0, 1] == 13
