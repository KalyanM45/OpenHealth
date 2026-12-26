"""The description of training pictures lets similar pictures through and stops others."""

import numpy as np
from app.vision.familiar import away, learn

from openhealth_ml.familiar import vary


def test_a_picture_from_the_set_is_near_and_another_is_far() -> None:
    rng = np.random.default_rng(0)
    seen = rng.normal(0, 0.1, (300, 60)) + np.eye(60)[0]
    known = learn(seen[:250])
    limit = np.quantile(away(seen[250:], known), 0.99)
    assert (away(seen[:250], known) <= limit * 1.2).mean() > 0.98
    assert away(rng.normal(0, 0.1, (20, 60)) + np.eye(60)[5], known).min() > limit * 1.5


def test_varied_copies_stay_pictures() -> None:
    picture = np.random.default_rng(0).integers(0, 255, (100, 80, 3), dtype=np.uint8)
    copy = vary(picture, np.random.default_rng(1))
    assert copy.dtype == np.uint8
    assert 60 <= copy.shape[0] <= 100 and 50 <= copy.shape[1] <= 80
