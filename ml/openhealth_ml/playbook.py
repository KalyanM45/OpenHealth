"""Looks at a dataset, says what is difficult about it, and works out what is worth trying.

    look_at(data) -> Profile -> plan(profile) -> Plan -> search(plan) -> the best pipeline

The rules prepare the data and narrow the search. They never pick the winner: cross-validation does.
Each rule has an experiment in `topics.py` and a page in `reports/playbook`.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from app.detectors.derived import DERIVED, DerivedFeatures
from app.detectors.preparation import Balanced, DropRepeats, PullInExtremes, ShortenTails
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import ParameterSampler
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler
from sklearn.svm import SVC

NOTABLE_GAPS = 0.05
LONG_TAIL = 2.0
NOTABLE_EXTREMES = 0.02
UNEVEN = 0.3
NOT_EVEN = 0.4  # below this share, training on evened-out groups competes with the usual approach
USUAL = "usual"
APPROACHES = {
    USUAL: "Learn from the people as they are",
    "weights": "Mistakes on the smaller group count more",
    "copies": "People from the smaller group are repeated",
    "blends": "New people are made up between similar ones (SMOTE)",
    "thinned": "People from the larger group are left out",
}
Key = tuple[str, str, int]  # approach, algorithm, number; number 0 has standard settings
REPEATED = 0.9
FEW, SOME = 50, 150  # people in the smaller group
MANY = 5000  # rows; above this a support vector machine takes minutes per setting, because its work grows with the square of them


@dataclass(frozen=True)
class Profile:
    """What a dataset is like, measured without looking at how well any model does."""

    people: int
    rows: int
    smaller_group: int
    smaller_share: float
    gaps: dict[str, float]
    long_tails: dict[str, float]
    extremes: dict[str, float]
    repeats: list[tuple[str, str]]


def look_at(x: pd.DataFrame, y: pd.Series, groups: pd.Series | None = None) -> Profile:
    # Repeated recordings of one person count once.
    people = x.assign(_y=y).groupby(groups).median() if groups is not None else x.assign(_y=y)
    share = float(people["_y"].mean())
    numeric = [c for c in x if x[c].nunique() > 5]
    low, high = x[numeric].quantile(0.25), x[numeric].quantile(0.75)
    reach = 3 * (high - low)
    outside = ((x[numeric] < low - reach) | (x[numeric] > high + reach)).mean()
    rho = people[numeric].corr("spearman").abs()
    return Profile(
        people=len(people),
        rows=len(x),
        smaller_group=round(min(share, 1 - share) * len(people)),
        smaller_share=min(share, 1 - share),
        gaps={c: float(v) for c, v in x.isna().mean().items() if v >= NOTABLE_GAPS},
        long_tails={c: float(v) for c, v in x[numeric].skew().items() if abs(v) >= LONG_TAIL},
        extremes={c: float(v) for c, v in outside.items() if v >= NOTABLE_EXTREMES},
        repeats=[(a, b) for i, a in enumerate(numeric) for b in numeric[i + 1 :] if rho.loc[a, b] >= REPEATED],
    )


@dataclass(frozen=True)
class Algorithm:
    """One kind of model: how it is built, whether scale matters to it, and which settings to try."""

    name: str
    build: Callable[[int], Any]
    settings: dict[str, list[Any]]
    needs_scaling: bool = False
    simple: bool = False  # few enough moving parts for a small dataset


ALGORITHMS = {
    a.name: a
    for a in (
        Algorithm(
            "logistic_regression",
            lambda seed: LogisticRegression(C=0.5, max_iter=3000, random_state=seed),
            {"C": [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0]},
            needs_scaling=True,
            simple=True,
        ),
        Algorithm(
            "support_vector_machine",
            lambda seed: SVC(probability=True, random_state=seed),
            {"C": [0.1, 0.3, 1.0, 3.0, 10.0], "gamma": ["scale", 0.01, 0.03, 0.1]},
            needs_scaling=True,
        ),
        Algorithm(
            "random_forest",
            lambda seed: RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=seed),
            {"min_samples_leaf": [2, 5, 10, 20], "max_features": ["sqrt", 0.5, 1.0]},
            simple=True,
        ),
        Algorithm(
            "extra_trees",
            lambda seed: ExtraTreesClassifier(n_estimators=200, min_samples_leaf=5, random_state=seed),
            {"min_samples_leaf": [2, 5, 10, 20], "max_features": ["sqrt", 0.5, 1.0]},
        ),
        Algorithm(
            "gradient_boosting",
            lambda seed: HistGradientBoostingClassifier(max_iter=80, learning_rate=0.06, max_leaf_nodes=8, random_state=seed),
            {
                "max_iter": [40, 80, 160],
                "learning_rate": [0.03, 0.06, 0.1],
                "max_leaf_nodes": [4, 8, 16],
                "min_samples_leaf": [10, 20, 40],
                "l2_regularization": [0.0, 1.0, 10.0],
            },
        ),
    )
}


@dataclass(frozen=True)
class Plan:
    algorithms: list[str]
    trials: int  # per algorithm
    preparations: dict[str, list[Any]]  # step name -> what may be tried there; None leaves the step out
    notes: list[str] = field(default_factory=list)
    approaches: list[str] = field(default_factory=lambda: [USUAL])


def plan(profile: Profile, disease_id: str) -> Plan:
    """The rules. Each adds something to try and says why; none of them forbids the plain version."""
    notes, steps = [], {}
    if DERIVED.get(disease_id):
        steps["ratios"] = [None, DerivedFeatures(disease_id)]
        notes.append("Ratios that doctors use exist for this condition, so they may compete with the plain inputs.")
    if profile.repeats:
        steps["repeats"] = [None, DropRepeats()]
        notes.append(f"{len(profile.repeats)} pairs of inputs say nearly the same, so dropping one of each is tried.")
    if profile.long_tails:
        steps["tails"] = [None, ShortenTails()]
        notes.append(f"{len(profile.long_tails)} inputs have long tails, so a log scale is tried.")
    if profile.extremes:
        steps["extremes"] = [None, PullInExtremes()]
        steps["scale"] = [StandardScaler(), RobustScaler()]
        notes.append(f"{len(profile.extremes)} inputs have many extreme values, so pulling them in and robust scaling are tried.")
    if profile.gaps:
        steps["fill"] = [SimpleImputer(strategy="median"), SimpleImputer(strategy="median", add_indicator=True)]
        notes.append(f"{len(profile.gaps)} inputs are often missing, so marking the gaps is tried as well as filling them.")
    approaches = [USUAL]
    if profile.smaller_share < NOT_EVEN:
        approaches = list(APPROACHES)
        notes.append(f"The smaller group is {profile.smaller_share:.0%} of people, so {len(APPROACHES) - 1} ways of evening out "
                     "the groups compete with the usual approach. Each gets the same algorithms and settings.")  # fmt: skip
    if profile.smaller_group < FEW:
        algorithms, trials = [a.name for a in ALGORITHMS.values() if a.simple], 6
        notes.append(f"Only {profile.smaller_group} people in the smaller group: simple models and a very small search.")
    else:
        algorithms, trials = list(ALGORITHMS), 10 if profile.smaller_group < SOME else 16
        if profile.rows > MANY:
            algorithms.remove("support_vector_machine")
            notes.append(f"{profile.rows:,} rows are too many for a support vector machine to be tried in reasonable time.")
        which = "every algorithm" if len(algorithms) == len(ALGORITHMS) else f"{len(algorithms)} algorithms"
        notes.append(f"{profile.smaller_group} people in the smaller group: {which}, {trials} settings each.")
    return Plan(algorithms, trials, steps, notes, approaches)


def pipeline(algorithm: Algorithm, seed: int, **steps: Any) -> Pipeline:
    """Always the same order: ratios, repeats, tails, extremes, gaps, scale, model."""
    order = [(name, steps.get(name) or "passthrough") for name in ("ratios", "repeats", "tails", "extremes")]
    order.append(("fill", steps.get("fill") or SimpleImputer(strategy="median")))
    scale = steps.get("scale") or StandardScaler()
    order.append(("scale", scale if algorithm.needs_scaling else "passthrough"))
    return Pipeline([*order, ("model", algorithm.build(seed))])


def candidates(todo: Plan, seed: int) -> dict[Key, Pipeline]:
    """For every approach and algorithm: standard settings, then random draws from its settings and the planned preparations."""
    found: dict[Key, Pipeline] = {}
    for name in todo.algorithms:
        algorithm = ALGORITHMS[name]
        plain = {0: pipeline(algorithm, seed)}
        space = {f"model__{k}": v for k, v in algorithm.settings.items()}
        prepare = {k: v for k, v in todo.preparations.items() if k != "scale" or algorithm.needs_scaling}
        space |= {k: list(range(len(v))) for k, v in prepare.items()}  # by position, because steps cannot be compared
        size = int(np.prod([len(v) for v in space.values()]))
        for number, draw in enumerate(ParameterSampler(space, min(todo.trials, size), random_state=seed), start=1):
            steps = {k: prepare[k][i] for k, i in draw.items() if k in prepare}
            settings = {k: v for k, v in draw.items() if k not in prepare}
            plain[number] = pipeline(algorithm, seed, **steps).set_params(**settings)
        # The same draws for every approach, so that approaches are compared like with like.
        found |= {(how, name, n): approach(p, how, seed) for how in todo.approaches for n, p in plain.items()}
    return found


def approach(plain: Pipeline, how: str, seed: int) -> Pipeline:
    return plain if how == USUAL else Pipeline([*plain.steps[:-1], ("model", Balanced(plain.named_steps["model"], how, seed))])


def describe(chosen: Pipeline) -> dict[str, Any]:
    """The choices inside a pipeline, in words a report can print."""
    names = {
        "DerivedFeatures": "with ratios", "DropRepeats": "repeats dropped", "ShortenTails": "log scale for long tails",
        "PullInExtremes": "extremes pulled in", "RobustScaler": "robust scaling",
    }  # fmt: skip
    steps = [names[type(s).__name__] for _, s in chosen.steps[:-1] if type(s).__name__ in names]
    if getattr(chosen.named_steps["fill"], "add_indicator", False):
        steps.append("gaps marked")
    model = chosen.named_steps["model"]
    how, model = (model.how, model.model) if isinstance(model, Balanced) else (USUAL, model)
    algorithm = next(a for a in ALGORITHMS.values() if type(a.build(0)) is type(model))
    return {"approach": how, "preparation": steps, "settings": {k: model.get_params()[k] for k in algorithm.settings}}
