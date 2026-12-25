"""Population Stability Index between training data and recent inputs. Training uses `profile` to write the reference."""

from collections.abc import Sequence
from typing import Any

import numpy as np

# Usual reading of PSI: below 0.1 stable, 0.1-0.25 worth watching, above 0.25 shifted.
WATCH, SHIFTED = 0.1, 0.25


def profile(values: Sequence[float], *, bins: int, categories: Sequence[float] | None = None) -> dict[str, Any]:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    entry: dict[str, Any] = {}
    if categories:
        entry["typical"] = float(max(categories, key=lambda c: (v == c).sum()))
        entry["categories"] = [float(c) for c in categories]
    else:
        entry["typical"] = float(np.median(v))
        entry["edges"] = np.unique(np.quantile(v, np.linspace(0, 1, bins + 1)[1:-1])).tolist()
    entry["proportions"] = _proportions(v, entry).tolist()
    return entry


def _proportions(v: np.ndarray, reference: dict[str, Any]) -> np.ndarray:
    if "categories" in reference:
        counts = np.array([(v == c).sum() for c in reference["categories"]])
    else:
        counts = np.bincount(np.searchsorted(reference["edges"], v, side="right"), minlength=len(reference["edges"]) + 1)
    return counts / max(counts.sum(), 1)


def psi(values: Sequence[float], reference: dict[str, Any]) -> float:
    expected = np.clip(np.asarray(reference["proportions"]), 1e-3, None)
    actual = np.clip(_proportions(np.asarray(values, dtype=float), reference), 1e-3, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def status(value: float) -> str:
    return "shifted" if value > SHIFTED else "watch" if value > WATCH else "stable"
