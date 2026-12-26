"""Pictures of something else are refused, not judged."""

import numpy as np
import pytest

from app.core.exceptions import InvalidInputError
from app.detectors.base import PhotoDetector
from app.detectors.catalog import SKIN
from app.vision.familiar import is_blank, learn
from app.vision.frames import FrameStack

RNG = np.random.default_rng(0)
PICTURE = RNG.integers(0, 255, (64, 64, 3), dtype=np.uint8)


class Models:
    """Two checks whose pictures point in different directions."""

    def __init__(self, sees: int) -> None:
        self.eye = self
        self.sees = sees

    def see(self, pictures):
        return RNG.normal(0, 0.05, (len(pictures), 40)) + np.eye(40)[self.sees]

    def familiar(self):
        made = {}
        for i, disease in enumerate(["skin", "nails"]):
            made[disease] = learn(RNG.normal(0, 0.05, (200, 40)) + np.eye(40)[i]) | {"limit": 1.5}
        return made


def recognise(sees: int, picture: np.ndarray = PICTURE) -> None:
    PhotoDetector(SKIN, Models(sees))._recognise(FrameStack([picture], 1), None)


def test_the_right_kind_of_picture_is_read() -> None:
    recognise(0)


@pytest.mark.parametrize("sees", [1, 7])
def test_other_pictures_are_refused(sees: int) -> None:
    with pytest.raises(InvalidInputError, match="does not look like"):
        recognise(sees)


def test_a_plain_colour_is_blank() -> None:
    red = np.full((64, 64, 3), (200, 30, 30), np.uint8)
    assert is_blank([red])
    with pytest.raises(InvalidInputError, match="nothing to see"):
        recognise(0, red)
