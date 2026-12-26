"""The playbook's experiments: one topic, the usual ways to deal with it, and what each did on our own datasets.

A topic is only tested on datasets that have the problem. Every option is scored on the same folds, so differences are paired.
"""

import argparse
import json
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from app.core.logging import get_logger
from app.detectors.derived import DerivedFeatures
from app.detectors.preparation import DropRepeats, PullInExtremes, ShortenTails, even_out
from joblib import Parallel, delayed
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.decomposition import PCA
from sklearn.experimental import enable_iterative_imputer  # noqa: F401 - makes IterativeImputer importable
from sklearn.impute import IterativeImputer, KNNImputer, SimpleImputer
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import ParameterSampler, cross_val_predict
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PowerTransformer, QuantileTransformer, RobustScaler, StandardScaler

from openhealth_ml import figures
from openhealth_ml.cli import run
from openhealth_ml.datasets import DATASETS, GROUP, TARGET, feature_names, spec
from openhealth_ml.playbook import ALGORITHMS, UNEVEN, Profile, look_at
from openhealth_ml.report import bullets, table
from openhealth_ml.train import folds

logger = get_logger("ml.topics")

OUT = Path("reports/playbook")
REPEATS, FOLDS, JOBS = 3, 5, 5
MATTERS = 0.002  # smaller changes in ROC AUC make no difference to anyone
LINEAR, BOOSTED, FOREST = "logistic_regression", "gradient_boosting", "random_forest"
Build = Callable[[str, int], Any]


class Rebalanced(ClassifierMixin, BaseEstimator):
    """Changes the training rows before fitting. Rows that are scored are never touched."""

    def __init__(self, model: Any, how: str, seed: int = 0) -> None:
        self.model, self.how, self.seed = model, how, seed

    def fit(self, x: Any, y: Any) -> "Rebalanced":
        x, y = np.asarray(x, float), np.asarray(y)
        rng = np.random.default_rng(self.seed)
        if self.how == "remove extremes":
            low, high = np.quantile(x, [0.25, 0.75], axis=0)
            reach = 3 * (high - low)
            keep = ((x >= low - reach) & (x <= high + reach) | (reach == 0)).all(axis=1)
            x, y = x[keep], y[keep]
        else:
            x, y = even_out(x, y, self.how, rng)
        self.model_ = clone(self.model).fit(x, y)
        self.classes_ = self.model_.classes_
        return self

    def predict_proba(self, x: Any) -> np.ndarray:
        return self.model_.predict_proba(np.asarray(x, float))

    def predict(self, x: Any) -> np.ndarray:
        return self.classes_[self.predict_proba(x).argmax(axis=1)]


def median() -> SimpleImputer:
    return SimpleImputer(strategy="median")


def model(name: str, seed: int, **settings: Any) -> Any:
    return ALGORITHMS[name].build(seed).set_params(**settings)


def with_steps(name: str, *before: Any, scale: Any = None, wrap: str | None = None, **settings: Any) -> Build:
    """A pipeline builder: steps, gap filling, scaling, then the model."""

    def build(disease_id: str, seed: int) -> Any:
        steps = [s(disease_id) if s is DerivedFeatures else clone(s) for s in before]
        final = model(name, seed, **settings)
        return make_pipeline(*steps, median(), scale or StandardScaler(), Rebalanced(final, wrap, seed) if wrap else final)

    return build


@dataclass(frozen=True)
class Option:
    name: str
    what: str
    build: dict[str, Build]  # per model; a model that cannot use the option is left out


@dataclass(frozen=True)
class Topic:
    slug: str
    title: str
    question: str
    problem: str
    has_it: Callable[[Profile], bool]
    where: str
    options: list[Option] = field(default_factory=list)  # the first is what the others are compared with


def both(first: str, second: str, *before: Any, **kwargs: Any) -> dict[str, Build]:
    return {n: with_steps(n, *before, **kwargs) for n in (first, second)}


def filled(name: str, *steps: Any) -> Build:
    return lambda _, seed: make_pipeline(*(clone(s) for s in steps), model(name, seed))


def _others(estimator: Any) -> Build:
    return lambda _, seed: make_pipeline(median(), StandardScaler(), clone(estimator))


TOPICS = {
    t.slug: t
    for t in (
        Topic(
            "missing-values",
            "Missing values",
            "What should go in the gaps?",
            "Not everybody had every test. Most models cannot read a gap, and dropping those people throws away data and changes who "
            "the model learns from. A gap can also carry meaning: doctors order tests for people they worry about.",
            lambda p: bool(p.gaps),
            "at least one input missing in 5% of rows",
            [
                Option("Median", "Fill with the middle value of the training people", {
                    LINEAR: filled(LINEAR, median(), StandardScaler()), BOOSTED: filled(BOOSTED, median())}),
                Option("Median and a flag", "Also tell the model that the value was missing", {
                    LINEAR: filled(LINEAR, SimpleImputer(strategy="median", add_indicator=True), StandardScaler()),
                    BOOSTED: filled(BOOSTED, SimpleImputer(strategy="median", add_indicator=True))}),
                Option("Similar people", "Average of the 10 most similar people (KNN)", {
                    n: filled(n, StandardScaler(), KNNImputer(n_neighbors=10)) for n in (LINEAR, BOOSTED)}),
                Option("Predicted", "Predict each gap from the other inputs (iterative imputer)", {
                    n: filled(n, StandardScaler(), IterativeImputer(max_iter=5, random_state=0)) for n in (LINEAR, BOOSTED)}),
                Option("Left empty", "Gradient boosting can read gaps as they are", {BOOSTED: filled(BOOSTED)}),
            ],
        ),
        Topic(
            "long-tails",
            "Long tails",
            "Should skewed values be reshaped?",
            "Many lab values are skewed: most people sit close together and a few are far above. A linear model then spends its "
            "effort on those few. A tree only asks whether a value is above or below a line, so reshaping should not matter to it.",
            lambda p: bool(p.long_tails),
            "at least one input with a skew of 2 or more",
            [
                Option("As measured", "No change", both(LINEAR, BOOSTED)),
                Option("Log scale", "Logarithm of inputs with a long upper tail", both(LINEAR, BOOSTED, ShortenTails())),
                Option("Yeo-Johnson", "Finds a power for every input that makes it bell-shaped", both(
                    LINEAR, BOOSTED, PowerTransformer())),
                Option("Ranks", "Replaces each value by its rank", both(
                    LINEAR, BOOSTED, QuantileTransformer(n_quantiles=50, output_distribution="normal", random_state=0))),
            ],
        ),
        Topic(
            "extreme-values",
            "Extreme values",
            "What should happen to outliers?",
            "An outlier can be a typing mistake or a very sick person. In medicine the second is common, and those people "
            "matter most. Linear models are pulled towards extremes; trees hardly notice them.",
            lambda p: bool(p.extremes),
            "at least one input with 2% of values far outside the usual range (three times the middle spread)",
            [
                Option("Leave them", "No change", both(LINEAR, BOOSTED)),
                Option("Pull them in", "Move values beyond the 1st and 99th percentile to that edge", both(
                    LINEAR, BOOSTED, PullInExtremes())),
                Option("Robust scaling", "Scale by the median and middle spread", {LINEAR: with_steps(LINEAR, scale=RobustScaler())}),
                Option("Remove the people", "Leave people with an extreme value out of training", both(
                    LINEAR, BOOSTED, wrap="remove extremes")),
            ],
        ),
        Topic(
            "uneven-groups",
            "Uneven groups",
            "Does balancing the classes help?",
            "When one person in twelve is ill, a model that always says healthy is right 92% of the time. The usual advice is to "
            "balance the groups. But the 50% cut-off is the real problem there, and it can simply be moved. This project always "
            "sets the cut-off itself.",
            lambda p: p.smaller_share < UNEVEN,
            "fewer than 30% of people in the smaller group",
            [
                Option("As they are", "No balancing; the cut-off is set afterwards", both(LINEAR, FOREST)),
                Option("Class weights", "Mistakes on the rare group count more", both(LINEAR, FOREST, class_weight="balanced")),
                Option("Copies", "Repeat people from the rare group (oversampling)", both(LINEAR, FOREST, wrap="copies")),
                Option("Blends", "Invent people between two similar rare ones (SMOTE)", both(LINEAR, FOREST, wrap="blends")),
                Option("Thinned out", "Drop people from the common group (undersampling)", both(LINEAR, FOREST, wrap="thinned")),
            ],
        ),
        Topic(
            "repeated-information",
            "Repeated information",
            "What if two inputs say the same?",
            "When inputs move together (multicollinearity), a linear model cannot tell which one matters. Its weights become "
            "unstable, even when its predictions stay fine.",
            lambda p: bool(p.repeats),
            "at least one pair of inputs with a rank correlation of 0.9 or more",
            [
                Option("Keep all", "No change", both(LINEAR, FOREST)),
                Option("Drop repeats", "Keep one of each pair", both(LINEAR, FOREST, DropRepeats())),
                Option("Combine (PCA)", "Merge inputs into a few independent ones", {
                    n: (lambda n: lambda _, s: make_pipeline(median(), StandardScaler(), PCA(0.95, random_state=0), model(n, s)))(n)
                    for n in (LINEAR, FOREST)}),
                Option("Hold back more", "Stronger regularisation (ridge, C = 0.05)", {LINEAR: with_steps(LINEAR, C=0.05)}),
            ],
        ),
        Topic(
            "helpful-ratios",
            "Helpful ratios",
            "Do ratios that doctors use help the model?",
            "Feature engineering adds inputs worked out from others, such as AST divided by ALT. It helps when a model cannot find "
            "the combination on its own, and adds noise when it can.",
            lambda p: True,
            "every dataset",
            [
                Option("Plain inputs", "No change", both(LINEAR, BOOSTED)),
                Option("With ratios", "Adds the ratios listed in each model's report", both(LINEAR, BOOSTED, DerivedFeatures)),
            ],
        ),
        Topic(
            "which-algorithm",
            "Which algorithm",
            "Is there one best algorithm?",
            "Each kind of model makes its own assumption: a straight line, similar neighbours, or many small trees. Which one fits "
            "depends on the data. All are compared with logistic regression, the simplest.",
            lambda p: True,
            "every dataset, with standard settings",
            [
                Option("Logistic regression", "A weighted sum", {"default": with_steps(LINEAR)}),
                Option("Naive Bayes", "Treats every input as independent", {"default": _others(GaussianNB())}),
                Option("Nearest neighbours", "Looks at the 15 most similar people", {"default": _others(KNeighborsClassifier(15))}),
                Option("Support vector machine", "The widest gap between the groups", {
                    "default": with_steps("support_vector_machine")}),
                Option("Random forest", "The average of 200 separate trees", {"default": with_steps(FOREST)}),
                Option("Extra trees", "Like a forest, with random splits", {"default": with_steps("extra_trees")}),
                Option("Gradient boosting", "Trees that each correct the last", {"default": with_steps(BOOSTED)}),
            ],
        ),
        Topic(
            "few-people",
            "Few people",
            "How much data does a model need?",
            "A flexible model can memorise a small dataset. A simple one cannot, so it often wins until there is enough data. Here "
            "models learn from smaller and smaller random parts of the training people and are scored on the same unseen ones.",
            lambda p: p.people >= 500,
            "at least 500 people",
        ),
        Topic(
            "tuning",
            "Tuning",
            "Does searching for better settings pay off?",
            "Every algorithm has settings. Trying many finds better ones, but also luckier ones: the winner's own score is too good, "
            "because it was picked for being high. Only people outside the search show the real gain.",
            lambda p: True,
            "every dataset, with gradient boosting, the algorithm with the most settings",
        ),
    )
}  # fmt: skip


@dataclass(frozen=True)
class Data:
    disease_id: str
    x: pd.DataFrame
    y: pd.Series
    groups: pd.Series | None

    @property
    def people(self) -> np.ndarray:
        return self.groups.to_numpy() if self.groups is not None else np.arange(len(self.y))


def load(disease_id: str) -> Data:
    df = pd.read_csv(Path("data/processed") / f"{disease_id}.csv")
    return Data(disease_id, df[feature_names(disease_id)].astype(float), df[TARGET], df.get(GROUP))


@delayed
def _predict(data: Data, build: Build, repeat: int) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        cv = folds(FOLDS, data.groups, repeat)
        return cross_val_predict(build(data.disease_id, repeat), data.x, data.y, groups=data.groups, cv=cv, method="predict_proba")[
            :, 1
        ]


def gain(data: Data, new: np.ndarray, old: np.ndarray, draws: int = 400) -> dict[str, Any]:
    """Change in ROC AUC, averaged over repeats, with an interval from resampling people."""
    y, rng = data.y.to_numpy(), np.random.default_rng(0)
    members = [np.flatnonzero(data.people == g) for g in np.unique(data.people)]

    def change(idx: np.ndarray) -> float:
        return float(np.mean([roc_auc_score(y[idx], a[idx]) - roc_auc_score(y[idx], b[idx]) for a, b in zip(new, old, strict=True)]))

    found = []
    while len(found) < draws:
        idx = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        if 0 < y[idx].mean() < 1:
            found.append(change(idx))
    low, high = np.percentile(found, [2.5, 97.5])
    return {"gain": round(change(np.arange(len(y))), 4), "low": round(low, 4), "high": round(high, 4)}


def verdict(row: dict[str, Any]) -> str:
    """Clear means that the whole interval is on one side of zero, and that the change is big enough to matter."""
    if abs(row["gain"]) < MATTERS or row["low"] <= 0 <= row["high"]:
        return "no clear difference"
    return "better" if row["gain"] > 0 else "worse"


def scores(data: Data, p: np.ndarray) -> dict[str, float]:
    y = data.y.to_numpy()
    each = {
        "roc_auc": [roc_auc_score(y, q) for q in p],
        "pr_auc": [average_precision_score(y, q) for q in p],
        "brier": [brier_score_loss(y, q) for q in p],
        "caught_at_half": [(q[y == 1] >= 0.5).mean() for q in p],
        "mean_probability": [q.mean() for q in p],
    }
    return {k: round(float(np.mean(v)), 4) for k, v in each.items()}


def compare_options(topic: Topic, datasets: list[Data]) -> list[dict[str, Any]]:
    jobs = [(d, name, o) for d in datasets for o in topic.options for name in o.build]
    work = (_predict(d, o.build[name], r) for d, name, o in jobs for r in range(REPEATS))
    flat = Parallel(n_jobs=JOBS)(work)
    found = {(d.disease_id, name, o.name): np.array(flat[i * REPEATS : (i + 1) * REPEATS]) for i, (d, name, o) in enumerate(jobs)}
    base = topic.options[0].name
    rows = []
    for d, name, o in jobs:
        p = found[d.disease_id, name, o.name]
        row = {"dataset": d.disease_id, "model": name, "option": o.name, "ill": round(float(d.y.mean()), 4), **scores(d, p)}
        rows.append(row if o.name == base else row | gain(d, p, found[d.disease_id, name, base]))
    return rows


@delayed
def _learn_from(data: Data, name: str, size: int, repeat: int) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rng, y = np.random.default_rng(repeat), data.y.to_numpy()
        p = np.zeros(len(y))
        for fit, test in folds(FOLDS, data.groups, repeat).split(data.x, data.y, data.groups):
            share = size / len(fit)
            part = np.concatenate(
                [rng.choice(f, max(round(len(f) * share), 3), replace=False) for f in (fit[y[fit] == 0], fit[y[fit] == 1])]
            )
            fitted = with_steps(name)(data.disease_id, repeat).fit(data.x.iloc[part], data.y.iloc[part])
            p[test] = fitted.predict_proba(data.x.iloc[test])[:, 1]
        return float(roc_auc_score(y, p))


def learning_curves(datasets: list[Data]) -> list[dict[str, Any]]:
    jobs = []
    for d in datasets:
        most = int(len(d.y) * (1 - 1 / FOLDS))
        sizes = [s for s in (40, 80, 160, 320, 640, 1280, 2560) if s < most]
        jobs += [(d, name, s) for name in (LINEAR, FOREST, BOOSTED) for s in (*sizes, most)]
    flat = Parallel(n_jobs=JOBS)(_learn_from(d, name, s, r) for d, name, s in jobs for r in range(REPEATS))
    return [
        {"dataset": d.disease_id, "model": name, "size": s, "roc_auc": round(float(np.mean(flat[i * REPEATS : (i + 1) * REPEATS])), 4)}
        for i, (d, name, s) in enumerate(jobs)
    ]


@delayed
def _tune(data: Data, trials: int, fit: np.ndarray, test: np.ndarray) -> tuple[np.ndarray, float]:
    """Searches inside the training people. Returns scores for the unseen ones, and the winner's own score."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        x, y = data.x.iloc[fit], data.y.iloc[fit]
        groups = None if data.groups is None else data.groups.iloc[fit]
        plain = with_steps(BOOSTED)(data.disease_id, 0)
        draws = [{}, *ParameterSampler(ALGORITHMS[BOOSTED].settings, trials, random_state=0)] if trials else [{}]
        best, top = plain, -1.0
        for draw in draws:
            tried = clone(plain).set_params(**{f"histgradientboostingclassifier__{k}": v for k, v in draw.items()})
            p = cross_val_predict(tried, x, y, groups=groups, cv=folds(4, groups, 0), method="predict_proba")[:, 1]
            if (score := roc_auc_score(y, p)) > top:
                best, top = tried, score
        return best.fit(x, y).predict_proba(data.x.iloc[test])[:, 1], top


def tuning(datasets: list[Data], budgets: tuple[int, ...] = (0, 5, 30)) -> list[dict[str, Any]]:
    splits = {d.disease_id: list(folds(FOLDS, d.groups, 0).split(d.x, d.y, d.groups)) for d in datasets}
    jobs = [(d, b, fit, test) for d in datasets for b in budgets for fit, test in splits[d.disease_id]]
    flat = iter(Parallel(n_jobs=JOBS)(_tune(d, b, fit, test) for d, b, fit, test in jobs))
    rows = []
    for d in datasets:
        base = None
        for b in budgets:
            p, own = np.zeros(len(d.y)), []
            for _, test in splits[d.disease_id]:
                p[test], top = next(flat)
                own.append(top)
            row = {"dataset": d.disease_id, "model": BOOSTED, "option": f"{b} settings tried" if b else "Standard settings",
                   "promised": round(float(np.mean(own)), 4), **scores(d, p[None])}  # fmt: skip
            base = p if base is None else base
            rows.append(row | gain(d, p[None], base[None]) if b else row)
    return rows


def verdicts(rows: list[dict[str, Any]]) -> list[str]:
    found = []
    for option in dict.fromkeys(r["option"] for r in rows if "gain" in r):
        of = [verdict(r) for r in rows if r["option"] == option]
        found.append(f"**{option}**: better in {of.count('better')}, worse in {of.count('worse')}, no clear difference in "
                     f"{of.count('no clear difference')} of {len(of)} comparisons.")  # fmt: skip
    return found


class TopicPage:
    """Writes the page of one topic from its results."""

    def __init__(self, topic: Topic, rows: list[dict[str, Any]], datasets: list[str], lessons: dict[str, Any]) -> None:
        self.topic, self.rows, self.datasets = topic, rows, datasets
        self.lesson = lessons.get(topic.slug, {})

    def write(self) -> None:
        t = self.topic
        self._draw()
        lines = [f"# {t.title}", "", f"**{t.question}**", "", t.problem, ""]
        if self.lesson:
            lines += ["## What we learned", "", *bullets(self.lesson["learned"]), f"**In the trainer:** {self.lesson['rule']}", ""]
        if t.options:
            lines += ["## What we tried", "", *table(["Option", "What it does"], [[o.name, o.what] for o in t.options])]
        names = ", ".join(spec(d).name for d in self.datasets)
        lines += [
            "## Tested on",
            "",
            f"Datasets with {t.where}: {names}." if t.where.startswith(("at", "fewer")) else f"Tested on {t.where}.",
            "",
        ]
        lines += ["## Results", "", f"![{t.title}](result.png)", ""]
        lines += self._results()
        lines += ["## How it was measured", "", self._method(), ""]
        lines += ["```bash", f"cd ml && dvc repro topic@{t.slug} playbook-pages", "```"]
        (OUT / t.slug / "README.md").write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n")

    def _draw(self) -> None:
        path = OUT / self.topic.slug / "result.png"
        names = {d: spec(d).name for d in self.datasets}
        if self.topic.slug == "few-people":
            figures.learning_curves(self.rows, names, path)
        else:
            figures.gains([r for r in self.rows if "gain" in r], names, path)

    def _method(self) -> str:
        if self.topic.slug == "few-people":
            return (
                f"{FOLDS}-fold cross-validation, repeated {REPEATS} times with other splits. The scored people are never learned from."
            )
        how = f"{FOLDS}-fold cross-validation"
        if self.topic.slug != "tuning":
            how += f", repeated {REPEATS} times with other splits"
        return (
            f"{how}. A person never sits on both sides, and everything is learned inside the training part. Intervals come from "
            "resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero "
            f"and the change is at least {MATTERS}. With this many comparisons a few will look clear by luck."
        )

    def _results(self) -> list[str]:
        slug = self.topic.slug
        if slug == "few-people":
            sizes = sorted({r["size"] for r in self.rows})
            lines = []
            for d in self.datasets:
                mine = [s for s in sizes if any(r["dataset"] == d and r["size"] == s for r in self.rows)]
                cells = {(r["model"], r["size"]): r["roc_auc"] for r in self.rows if r["dataset"] == d}
                body = [[m.replace("_", " "), *(f"{cells[m, s]:.3f}" for s in mine)] for m in (LINEAR, FOREST, BOOSTED)]
                lines += [f"### {spec(d).name}", "", *table(["ROC AUC after learning from", *(f"{s} people" for s in mine)], body)]
            return lines
        lines = bullets(verdicts(self.rows))
        extra = {
            "tuning": [("promised", "Score in the search")],
            "uneven-groups": [("caught_at_half", "Caught at a 50% cut-off"), ("mean_probability", "Average probability")],
        }.get(slug, [])
        for name in dict.fromkeys(r["model"] for r in self.rows):
            body = []
            for r in (r for r in self.rows if r["model"] == name):
                change = f"{r['gain']:+.3f} ({r['low']:+.3f} to {r['high']:+.3f})" if "gain" in r else ""
                outcome = verdict(r) if "gain" in r else ""
                cells = [f"{r[k]:.3f}" for k, _ in extra]
                body.append([spec(r["dataset"]).name, r["option"], f"{r['roc_auc']:.3f}", change, f"{r['brier']:.3f}", *cells,
                             f"**{outcome}**" if outcome in ("better", "worse") else outcome])  # fmt: skip
            if name != "default":
                lines += [f"### {name.replace('_', ' ').capitalize()}", ""]
            lines += table(["Dataset", "Option", "ROC AUC", "Change", "Brier", *(label for _, label in extra), ""], body)
        return lines


def index(lessons: dict[str, Any]) -> str:
    rows = [[f"[{t.title}]({t.slug}/README.md)", t.question, lessons[t.slug]["short"]] for t in TOPICS.values()]
    intro = "What makes a dataset difficult, what people usually do about it, and what that did on the datasets here."
    lines = ["# The playbook", "", intro, "The automatic trainer follows these answers.", ""]
    lines += table(["Topic", "Question", "Short answer"], rows)
    return "\n".join(lines).rstrip() + "\n"


def measure(topic: Topic) -> None:
    datasets = [d for d in map(load, DATASETS) if topic.has_it(look_at(d.x, d.y, d.groups))]
    logger.info("Testing %s", topic.title.lower(), extra={"datasets": [d.disease_id for d in datasets]})
    special = {"few-people": learning_curves, "tuning": tuning}
    rows = special[topic.slug](datasets) if topic.slug in special else compare_options(topic, datasets)
    path = OUT / topic.slug / "results.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=1) + "\n", newline="\n")
    for line in verdicts(rows):
        logger.info(line.replace("**", ""))


def write_pages() -> None:
    lessons = yaml.safe_load(Path("lessons.yaml").read_text(encoding="utf8"))
    for topic in TOPICS.values():
        rows = json.loads((OUT / topic.slug / "results.json").read_text())
        TopicPage(topic, rows, list(dict.fromkeys(r["dataset"] for r in rows)), lessons).write()
    (OUT / "README.md").write_text(index(lessons), encoding="utf8", newline="\n")
    logger.info("Playbook written", extra={"topics": len(TOPICS)})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("topic", choices=[*TOPICS, "pages"], help="run one experiment, or write all pages from saved results")
    args = parser.parse_args()
    if args.topic == "pages":
        write_pages()
    else:
        measure(TOPICS[args.topic])


if __name__ == "__main__":
    run(main)
