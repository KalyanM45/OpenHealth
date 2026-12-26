"""Train, evaluate and package one disease model.

Performance is estimated with nested cross-validation: the inner folds choose the algorithm and the
decision threshold, guided by the playbook, and the outer folds score that whole procedure on people it never saw. The packaged
model repeats the same procedure on all rows. These datasets are too small to spare a fixed test set.
"""

import argparse
import hashlib
import pickle
import warnings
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
from joblib import Parallel, delayed
from sklearn.base import clone
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold, cross_val_predict

from openhealth_ml.cli import run
from openhealth_ml.datasets import DATASETS, GROUP, TARGET, feature_names, spec
from openhealth_ml.measures import DECIDER, best_by_measure, measure
from openhealth_ml.playbook import ALGORITHMS, USUAL, Key, candidates, describe, look_at, pipeline, plan
from openhealth_ml.tracking import RunTracker

logger = get_logger("ml.train")

# scikit-learn 1.5 passes SciPy an option that newer versions ignore, and says so on every fit.
warnings.filterwarnings("ignore", message="Unknown solver options: iprint")


REPEATS = 5  # shuffles per input when measuring its importance
JOBS = 4
STANDARD, PLAYBOOK = "standard", "playbook"
BASELINE = ("logistic_regression", "random_forest", "gradient_boosting")  # tried with standard settings as the simple version


def simplest_good(losses: dict[Key, np.ndarray]) -> Key:
    """The one-standard-error rule: tuning or evening out the groups is used only when its gain is larger than the noise in it.

    `losses` holds one loss per person for each candidate, so candidates are compared on the same people.
    """
    means = {k: float(v.mean()) for k, v in losses.items()}
    best = min(means, key=means.get)
    untuned = min((k for k in means if k[0] == USUAL and k[2] == 0), key=means.get)
    gap = losses[untuned] - losses[best]
    return untuned if gap.mean() <= gap.std(ddof=1) / np.sqrt(len(gap)) else best


def folds(n: int, groups: pd.Series | None, seed: int) -> StratifiedKFold | StratifiedGroupKFold:
    kind = StratifiedKFold if groups is None else StratifiedGroupKFold
    return kind(n_splits=n, shuffle=True, random_state=seed)


EVEN = 0.5  # nobody who is more likely ill than healthy may be cleared


def pick_threshold(y: np.ndarray, p: np.ndarray, target_sensitivity: float) -> float:
    """The highest cut-off that still catches `target_sensitivity` of the positives, but never above `EVEN`.

    Without that limit a very good model gets a cut-off near 1: it clears people it calls 95% likely to be ill, because the
    target is already met without them.
    """
    _, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    return float(np.clip(thresholds[np.argmax(tpr >= target_sensitivity)], 0.01, EVEN))


def _rates(y: np.ndarray, flagged: np.ndarray) -> tuple[float, float]:
    return float(flagged[y == 1].mean()), float((~flagged[y == 0]).mean())


def _interval(values: list[float]) -> list[float]:
    return [round(float(v), 4) for v in np.percentile(values, [2.5, 97.5])]


def evaluate(y: np.ndarray, p: np.ndarray, flagged: np.ndarray, threshold: float, groups: np.ndarray, seed: int) -> dict[str, Any]:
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

    return {**measure(y, p, flagged, threshold), "ci95": {k: _interval(v) for k, v in draws.items()}}


def compare(y: np.ndarray, p: np.ndarray, plain: np.ndarray, groups: np.ndarray, seed: int) -> dict[str, Any]:
    """Is `p` better than `plain`? The same people are scored both ways, so the difference is paired. Gains above 0 are better."""
    rng = np.random.default_rng(seed)
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    gains, closer = [], []
    off, off_plain = (p - y) ** 2, (plain - y) ** 2
    for _ in range(1000):
        idx = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        if len(np.unique(y[idx])) == 2:
            gains.append(roc_auc_score(y[idx], p[idx]) - roc_auc_score(y[idx], plain[idx]))
            closer.append(off_plain[idx].mean() - off[idx].mean())
    return {
        "roc_auc_standard": round(float(roc_auc_score(y, plain)), 4),
        "brier_standard": round(float(brier_score_loss(y, plain)), 4),
        "roc_auc_gain": round(float(roc_auc_score(y, p) - roc_auc_score(y, plain)), 4),
        "roc_auc_gain_ci95": _interval(gains),
        "brier_gain": round(float((off_plain - off).mean()), 4),
        "brier_gain_ci95": _interval(closer),
    }


def importance(names: list[str], y: np.ndarray, unseen: "Unseen") -> dict[str, float]:
    """How much ROC AUC falls when one entered value is swapped between unseen people. Pooled over folds, because a fold of a
    small dataset can hold a single class."""
    base = roc_auc_score(y, unseen.p)
    falls = {n: round(float(base - np.mean([roc_auc_score(y, s) for s in unseen.shuffled[i]])), 4) for i, n in enumerate(names)}
    return dict(sorted(falls.items(), key=lambda item: -item[1]))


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


def reference_profile(disease_id: str, x: pd.DataFrame, y: pd.Series, bins: int) -> dict[str, Any]:
    """Training distribution per feature, which serving compares live inputs against.

    What counts as typical comes from healthy people only: in a clinic's data most people may be ill.
    """
    reference = {}
    for f in spec(disease_id).features:
        categories = [o.value for o in f.options] if f.options else None
        healthy = x.loc[y == 0, f.name].dropna()
        reference[f.name] = profile(x[f.name], bins=bins, categories=categories)
        reference[f.name]["typical"] = profile(healthy, bins=bins, categories=categories)["typical"]
        if categories is None:
            reference[f.name]["healthy"] = [round(float(q), 4) for q in healthy.quantile([0.1, 0.9])]
    return reference


@dataclass(frozen=True)
class Selection:
    """The candidate that won, fitted, with its decision threshold."""

    name: str
    model: Any
    threshold: float
    choice: dict[str, Any]  # preparation and settings
    tried: list[dict[str, Any]]
    notes: list[str]


@dataclass(frozen=True)
class Unseen:
    """What models said about people they were not trained on, for one way of choosing models."""

    p: np.ndarray
    flagged: np.ndarray
    shuffled: np.ndarray  # scores with one input shuffled: input, repeat, person
    chosen: list[str]
    thresholds: list[float]


@delayed
def _scored(model: Any, x: pd.DataFrame, y: pd.Series, groups: pd.Series | None, cv: Any) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return cross_val_predict(model, x, y, groups=groups, cv=cv, method="predict_proba")[:, 1]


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

        unseen = self._cross_validate(x, y, groups)
        truth = y.to_numpy()
        people = groups.to_numpy() if groups is not None else np.arange(len(df))
        playbook = compare(truth, unseen[PLAYBOOK].p, unseen[STANDARD].p, people, self.seed)
        # Served only if it clearly beats the simple one on the deciding measure, with unseen people.
        use = PLAYBOOK if playbook[f"{DECIDER}_gain_ci95"][0] > 0 else STANDARD
        p, flagged = unseen[use].p, unseen[use].flagged
        picked = self.select(x, y, groups)
        final = picked[use]
        logger.info("Selected %s", final.name, extra={"way": use, **final.choice, "threshold": round(final.threshold, 4)})

        sexes = by_sex(self.disease_id, x, truth, p, flagged)
        manifest = {
            "disease_id": self.disease_id,
            "algorithm": final.name,
            "way": use,
            "choice": final.choice,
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
                **evaluate(truth, p, flagged, final.threshold, people, self.seed),
                **curves(truth, p),
                "by_sex": sexes,
                "tried": final.tried,
                "notes": final.notes,
                "algorithms_chosen_per_fold": {k: v.chosen for k, v in unseen.items()},
                "playbook": playbook,
                **self._approaches(truth, unseen, picked, people),
                "importance": importance(list(x.columns), truth, unseen[use]),
            },
            "reference": reference_profile(self.disease_id, x, y, self.params["drift"]["bins"]),
        }
        return final.model, manifest

    def _approaches(
        self, y: np.ndarray, unseen: dict[str, Unseen], picked: dict[str, Selection], people: np.ndarray
    ) -> dict[str, Any]:
        """The best model of every approach, scored on the same unseen people with every measure."""
        rows = {}
        for how in (k for k in unseen if k not in (STANDARD, PLAYBOOK)):
            u, base = unseen[how], unseen[USUAL]
            rows[how] = {
                "algorithm": picked[how].name,
                "per_fold": u.chosen,
                **measure(y, u.p, u.flagged, float(np.mean(u.thresholds))),
                "against_usual": None if how == USUAL else compare(y, u.p, base.p, people, self.seed),
            }
        return {"approaches": rows, "best_by_measure": best_by_measure(rows)}

    def select(self, x: pd.DataFrame, y: pd.Series, groups: pd.Series | None) -> dict[str, Selection]:
        """The best simple model, and the best the playbook finds for data like this. Sees only the people it is given."""
        todo = plan(look_at(x, y, groups), self.disease_id)
        models = candidates(todo, self.seed) | {(USUAL, name, 0): pipeline(ALGORITHMS[name], self.seed) for name in BASELINE}
        cv = folds(self.params["cv"]["inner_folds"], groups, self.seed)
        oof = dict(zip(models, Parallel(n_jobs=JOBS)(_scored(m, x, y, groups, cv) for m in models.values()), strict=True))
        # Brier rewards both ranking and calibration, and the UI shows the probability itself.
        people = groups if groups is not None else pd.Series(np.arange(len(y)), index=y.index)
        losses = {key: ((p - y) ** 2).groupby(people).mean().to_numpy() for key, p in oof.items()}
        brier = {key: float(brier_score_loss(y, p)) for key, p in oof.items()}
        picks = {
            STANDARD: min(((USUAL, name, 0) for name in BASELINE), key=brier.get),
            PLAYBOOK: simplest_good({k: v for k, v in losses.items() if k[1] in todo.algorithms}),
            **{how: min((k for k in brier if k[0] == how), key=brier.get) for how in todo.approaches},
        }
        tried = []
        for how, name in dict.fromkeys(k[:2] for k in models):
            mine = [k for k in models if k[:2] == (how, name)]
            best = min(mine, key=brier.get)
            row = {
                "algorithm": name,
                "standard": brier[how, name, 0],
                "best": brier[best],
                "settings_tried": len(mine),
            }
            tried.append(row | describe(models[best]) | ({} if best[2] else {"preparation": [], "settings": "standard"}))
        fitted = {
            key: Selection(
                name=key[1],
                model=clone(models[key]).fit(x, y),
                threshold=pick_threshold(y.to_numpy(), oof[key], self.params["target_sensitivity"]),
                choice=describe(models[key]),
                tried=tried,
                notes=todo.notes,
            )
            for key in set(picks.values())
        }
        return {way: fitted[key] for way, key in picks.items()}

    def _cross_validate(self, x: pd.DataFrame, y: pd.Series, groups: pd.Series | None) -> dict[str, Unseen]:
        """Scores for every person from a model, chosen without them, that never saw them."""
        n = len(x)
        ways = [STANDARD, PLAYBOOK, *plan(look_at(x, y, groups), self.disease_id).approaches]
        results = {w: Unseen(np.zeros(n), np.zeros(n, dtype=bool), np.zeros((x.shape[1], REPEATS, n)), [], []) for w in ways}
        outer = folds(self.params["cv"]["outer_folds"], groups, self.seed)
        for number, (fit_idx, test_idx) in enumerate(outer.split(x, y, groups), start=1):
            picked = self.select(x.iloc[fit_idx], y.iloc[fit_idx], None if groups is None else groups.iloc[fit_idx])
            for way, r in results.items():
                best = picked.get(way, picked[USUAL])  # a fold can fall just on the other side of a rule
                r.thresholds.append(best.threshold)
                r.p[test_idx] = best.model.predict_proba(x.iloc[test_idx])[:, 1]
                r.flagged[test_idx] = r.p[test_idx] >= best.threshold
                if way in (STANDARD, PLAYBOOK):
                    r.shuffled[:, :, test_idx] = self._shuffled_scores(best.model, x.iloc[test_idx])
                r.chosen.append(", ".join([best.name, best.choice["approach"], *best.choice["preparation"]]))
            logger.info(
                "Fold %d of %d",
                number,
                self.params["cv"]["outer_folds"],
                extra={k: results[k].chosen[-1] for k in (STANDARD, PLAYBOOK)},
            )
        return results

    def _shuffled_scores(self, model: Any, x: pd.DataFrame) -> np.ndarray:
        rng = np.random.default_rng(self.seed)
        copies = pd.concat([x.assign(**{n: rng.permutation(x[n].to_numpy())}) for n in x.columns for _ in range(REPEATS)])
        return model.predict_proba(copies)[:, 1].reshape(x.shape[1], REPEATS, len(x))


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
