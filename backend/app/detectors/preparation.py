"""Steps that prepare inputs, and ways to train on uneven groups. They are saved inside a model, so the API must be able to load them.

All of them accept gaps and learn only from the rows they are fitted on.
"""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin, clone


class _Step(BaseEstimator, TransformerMixin):
    columns_: list[str]

    def get_feature_names_out(self, input_features: Any = None) -> np.ndarray:
        return np.array(self.columns_, dtype=object)


class ShortenTails(_Step):
    """Puts inputs with a long upper tail on a log scale. Inputs that can be negative are left alone."""

    def __init__(self, skew: float = 2.0) -> None:
        self.skew = skew

    def fit(self, x: pd.DataFrame, y: Any = None) -> "ShortenTails":
        self.columns_ = list(x.columns)
        self.long_ = [c for c in x if x[c].min() >= 0 and x[c].nunique() > 2 and x[c].skew() >= self.skew]
        return self

    def transform(self, x: pd.DataFrame) -> pd.DataFrame:
        return x.assign(**{c: np.log1p(x[c].clip(lower=0)) for c in self.long_})


class PullInExtremes(_Step):
    """Moves values beyond the usual range to its edge. Nobody is removed."""

    def __init__(self, share: float = 0.01) -> None:
        self.share = share

    def fit(self, x: pd.DataFrame, y: Any = None) -> "PullInExtremes":
        self.columns_ = list(x.columns)
        self.low_, self.high_ = x.quantile(self.share), x.quantile(1 - self.share)
        return self

    def transform(self, x: pd.DataFrame) -> pd.DataFrame:
        return x.clip(self.low_, self.high_, axis=1)


class DropRepeats(_Step):
    """Leaves out an input that says nearly the same as an earlier one."""

    def __init__(self, limit: float = 0.9) -> None:
        self.limit = limit

    def fit(self, x: pd.DataFrame, y: Any = None) -> "DropRepeats":
        rho = x.corr("spearman").abs()
        self.columns_ = []
        for name in x.columns:
            if not (rho.loc[name, self.columns_] >= self.limit).any():
                self.columns_.append(name)
        return self

    def transform(self, x: pd.DataFrame) -> pd.DataFrame:
        return x[self.columns_]


def even_out(x: np.ndarray, y: np.ndarray, how: str, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Makes both groups the same size: `copies`, `blends` (SMOTE) or `thinned`."""
    rare = int(y.mean() < 0.5)
    few, many = np.flatnonzero(y == rare), np.flatnonzero(y != rare)
    if how == "copies":
        extra = rng.choice(few, len(many) - len(few))
        return np.vstack([x, x[extra]]), np.r_[y, y[extra]]
    if how == "thinned":
        keep = np.r_[few, rng.choice(many, len(few), replace=False)]
        return x[keep], y[keep]
    if how == "blends":  # new points on the line between two neighbours of the rare group
        from sklearn.neighbors import NearestNeighbors

        near = NearestNeighbors(n_neighbors=min(6, len(few))).fit(x[few]).kneighbors(x[few], return_distance=False)[:, 1:]
        start = rng.integers(len(few), size=len(many) - len(few))
        end = near[start, rng.integers(near.shape[1], size=len(start))]
        made = x[few][start] + rng.uniform(size=(len(start), 1)) * (x[few][end] - x[few][start])
        return np.vstack([x, made]), np.r_[y, np.full(len(made), rare)]
    raise ValueError(how)


class Balanced(ClassifierMixin, BaseEstimator):
    """Trains as if both groups were the same size, then puts the probabilities back to how common the condition really is."""

    def __init__(self, model: Any = None, how: str = "weights", seed: int = 0) -> None:
        self.model, self.how, self.seed = model, how, seed

    def fit(self, x: Any, y: Any) -> "Balanced":
        x, y = np.asarray(x, float), np.asarray(y)
        ill = float(y.mean())
        self.odds_ = ill / (1 - ill)
        if self.how == "weights":
            self.model_ = clone(self.model).fit(x, y, sample_weight=np.where(y == 1, 0.5 / ill, 0.5 / (1 - ill)))
        else:
            self.model_ = clone(self.model).fit(*even_out(x, y, self.how, np.random.default_rng(self.seed)))
        self.classes_ = self.model_.classes_
        return self

    def predict_proba(self, x: Any) -> np.ndarray:
        p = self.model_.predict_proba(np.asarray(x, float))[:, 1]
        p = np.clip(p * self.odds_ / (p * self.odds_ + 1 - p), 0, 1)  # rounding can overshoot 1
        return np.column_stack([1 - p, p])

    def predict(self, x: Any) -> np.ndarray:
        return self.classes_[self.predict_proba(x).argmax(axis=1)]
