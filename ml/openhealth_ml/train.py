"""Train, evaluate and package one disease model.

Performance is estimated with nested cross-validation: the inner folds choose the algorithm and the
decision threshold, and the outer folds score that whole procedure on people it never saw. The packaged
model repeats the same procedure on all rows. These datasets are too small to spare a fixed test set.
"""

import argparse
import hashlib
import pickle
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn
import yaml
from app.core.logging import get_logger
from app.monitoring.drift import profile
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from openhealth_ml.cli import run
from openhealth_ml.datasets import DATASETS, GROUP, TARGET, feature_names, spec
from openhealth_ml.tracking import RunTracker

logger = get_logger("ml.train")


def candidates(seed: int) -> dict[str, Any]:
    """Only scikit-learn classes, so the serving image can unpickle a model without training code."""
    impute = SimpleImputer(strategy="median")
    return {
        "logistic_regression": make_pipeline(impute, StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)),
        "random_forest": make_pipeline(impute, RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=seed)),
        "gradient_boosting": make_pipeline(
            impute, HistGradientBoostingClassifier(max_iter=80, learning_rate=0.06, max_leaf_nodes=8, random_state=seed)
        ),
    }


def folds(n: int, groups: pd.Series | None, seed: int) -> StratifiedKFold | StratifiedGroupKFold:
    kind = StratifiedKFold if groups is None else StratifiedGroupKFold
    return kind(n_splits=n, shuffle=True, random_state=seed)


def pick_threshold(y: np.ndarray, p: np.ndarray, target_sensitivity: float) -> float:
    """The highest cut-off that still catches `target_sensitivity` of the positives."""
    _, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    return float(np.clip(thresholds[np.argmax(tpr >= target_sensitivity)], 0.01, 0.99))


def _rates(y: np.ndarray, flagged: np.ndarray) -> tuple[float, float]:
    return float(flagged[y == 1].mean()), float((~flagged[y == 0]).mean())


def _interval(values: list[float]) -> list[float]:
    return [round(float(v), 4) for v in np.percentile(values, [2.5, 97.5])]


def evaluate(y: np.ndarray, p: np.ndarray, flagged: np.ndarray, groups: np.ndarray, seed: int) -> dict[str, Any]:
    sensitivity, specificity = _rates(y, flagged)
    brier = float(brier_score_loss(y, p))
    base = float(brier_score_loss(y, np.full_like(p, y.mean())))

    # Resample people rather than rows, so repeated recordings do not make the intervals look too tight.
    rng = np.random.default_rng(seed)
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    draws: dict[str, list[float]] = {"roc_auc": [], "sensitivity": [], "specificity": []}
    for _ in range(1000):
        idx = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        if len(np.unique(y[idx])) < 2:
            continue
        sens, spec = _rates(y[idx], flagged[idx])
        draws["roc_auc"].append(roc_auc_score(y[idx], p[idx]))
        draws["sensitivity"].append(sens)
        draws["specificity"].append(spec)

    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "sensitivity": round(sensitivity, 4),
        "specificity": round(specificity, 4),
        "brier": round(brier, 4),
        "brier_skill": round(1 - brier / base, 4),
        "ci95": {k: _interval(v) for k, v in draws.items()},
    }


def curves(y: np.ndarray, p: np.ndarray) -> dict[str, Any]:
    fpr, tpr, _ = roc_curve(y, p)
    keep = np.unique(np.linspace(0, len(fpr) - 1, 60).astype(int))
    calibration = []
    for chunk in np.array_split(np.argsort(p, kind="stable"), 6):
        calibration.append(
            {"predicted": round(float(p[chunk].mean()), 4), "observed": round(float(y[chunk].mean()), 4), "n": len(chunk)}
        )
    return {"roc": [[round(float(fpr[i]), 4), round(float(tpr[i]), 4)] for i in keep], "calibration": calibration}


def by_sex(disease_id: str, x: pd.DataFrame, y: np.ndarray, p: np.ndarray, flagged: np.ndarray) -> list[dict[str, Any]]:
    field = next((f for f in spec(disease_id).features if f.label == "Sex"), None)
    rows = []
    for option in (field.options or []) if field else []:
        mask = (x[field.name] == option.value).to_numpy()
        sensitivity, specificity = _rates(y[mask], flagged[mask])
        rows.append(
            {
                "name": option.label,
                "n": int(mask.sum()),
                "roc_auc": round(float(roc_auc_score(y[mask], p[mask])), 4),
                "sensitivity": round(sensitivity, 4),
                "specificity": round(specificity, 4),
            }
        )
    return rows


def sex_gap(rows: list[dict[str, Any]], limit: float = 0.05) -> list[str]:
    """Says so in plain words when the model misses clearly more women than men, or the reverse."""
    if len(rows) != 2 or abs(rows[0]["sensitivity"] - rows[1]["sensitivity"]) < limit:
        return []
    shares = {r["name"]: f"{r['sensitivity']:.0%}" for r in rows}
    return [f"In testing it caught {shares['Female']} of women and {shares['Male']} of men who had the condition."]


def reference_profile(disease_id: str, x: pd.DataFrame, bins: int) -> dict[str, Any]:
    """Training distribution per feature, which serving compares live inputs against."""
    return {
        f.name: profile(x[f.name], bins=bins, categories=[o.value for o in f.options] if f.options else None)
        for f in spec(disease_id).features
    }


@dataclass(frozen=True)
class Selection:
    """The algorithm that won, fitted, with its decision threshold."""

    name: str
    model: Any
    threshold: float
    brier: dict[str, float]


class ClinicalTrainer:
    """Chooses, tests and packages the model for one condition."""

    def __init__(self, disease_id: str, params: dict) -> None:
        self.disease_id = disease_id
        self.params = params
        self.seed: int = params["seed"]
        self.source = DATASETS[disease_id]

    def train(self, data_path: Path) -> tuple[Any, dict[str, Any]]:
        df = pd.read_csv(data_path)
        x, y = df[feature_names(self.disease_id)].astype(float), df[TARGET]
        groups = df[GROUP] if GROUP in df else None
        logger.info("Training", extra={"disease": self.disease_id, "rows": len(df)})

        p, flagged, chosen = self._cross_validate(x, y, groups)
        final = self.select(x, y, groups)
        logger.info("Selected %s", final.name, extra={"threshold": round(final.threshold, 4)})

        truth = y.to_numpy()
        people = groups.to_numpy() if groups is not None else np.arange(len(df))
        sexes = by_sex(self.disease_id, x, truth, p, flagged)
        manifest = {
            "disease_id": self.disease_id,
            "algorithm": final.name,
            "threshold": round(final.threshold, 4),
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "sklearn_version": sklearn.__version__,
            "features": list(x.columns),
            "data": {
                "title": self.source.title,
                "url": self.source.url,
                "sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
                "rows": len(df),
                "people": len(np.unique(people)),
                "positive_rate": round(float(truth.mean()), 4),
                "population": self.source.population,
                "caveats": [*self.source.caveats, *sex_gap(sexes)],
            },
            "evaluation": {
                "method": f"Nested {self.params['cv']['outer_folds']}-fold cross-validation"
                + (", each person kept in a single fold" if groups is not None else ""),
                **evaluate(truth, p, flagged, people, self.seed),
                **curves(truth, p),
                "by_sex": sexes,
                "candidates_brier": {k: round(v, 4) for k, v in final.brier.items()},
                "algorithms_chosen_per_fold": chosen,
            },
            "reference": reference_profile(self.disease_id, x, self.params["drift"]["bins"]),
        }
        return final.model, manifest

    def select(self, x: pd.DataFrame, y: pd.Series, groups: pd.Series | None) -> Selection:
        cv = folds(self.params["cv"]["inner_folds"], groups, self.seed)
        models = candidates(self.seed)
        oof = {name: cross_val_predict(m, x, y, groups=groups, cv=cv, method="predict_proba")[:, 1] for name, m in models.items()}
        # Brier rewards both ranking and calibration, and the UI shows the probability itself.
        scores = {name: float(brier_score_loss(y, p)) for name, p in oof.items()}
        best = min(scores, key=scores.get)
        threshold = pick_threshold(y.to_numpy(), oof[best], self.params["target_sensitivity"])
        return Selection(best, clone(models[best]).fit(x, y), threshold, scores)

    def _cross_validate(self, x: pd.DataFrame, y: pd.Series, groups: pd.Series | None) -> tuple[np.ndarray, np.ndarray, list[str]]:
        """Scores for every person from a model, chosen without them, that never saw them."""
        p, flagged, chosen = np.zeros(len(x)), np.zeros(len(x), dtype=bool), []
        outer = folds(self.params["cv"]["outer_folds"], groups, self.seed)
        for number, (fit_idx, test_idx) in enumerate(outer.split(x, y, groups), start=1):
            fitted = self.select(x.iloc[fit_idx], y.iloc[fit_idx], None if groups is None else groups.iloc[fit_idx])
            p[test_idx] = fitted.model.predict_proba(x.iloc[test_idx])[:, 1]
            flagged[test_idx] = p[test_idx] >= fitted.threshold
            chosen.append(fitted.name)
            logger.info("Fold %d of %d", number, self.params["cv"]["outer_folds"], extra={"algorithm": fitted.name})
        return p, flagged, chosen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("disease", choices=DATASETS)
    parser.add_argument("--params", type=Path, default=Path("params.yaml"))
    parser.add_argument("--no-mlflow", action="store_true")
    args = parser.parse_args()

    params = yaml.safe_load(args.params.read_text())
    model, manifest = ClinicalTrainer(args.disease, params).train(Path("data/processed") / f"{args.disease}.csv")

    blob = pickle.dumps(model)
    manifest["model_sha256"] = hashlib.sha256(blob).hexdigest()
    manifest["model_file"] = "model.pkl"
    out = Path("models") / args.disease
    out.mkdir(parents=True, exist_ok=True)
    (out / "model.pkl").write_bytes(blob)
    RunTracker(args.disease, out, use_mlflow=not args.no_mlflow).record(manifest, {"seed": params["seed"], **params["cv"]})


if __name__ == "__main__":
    run(main)
