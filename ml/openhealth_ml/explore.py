"""Looks at a clinical dataset before anything is trained: quality, distributions, hypothesis tests and overlap.

The tests describe the data. They do not choose the model's inputs: choosing on all rows would leak the answers into the
evaluation, so that happens inside the training folds (see `train.py`).
"""

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from app.core.logging import get_logger
from scipy import stats

from openhealth_ml import figures
from openhealth_ml.cli import run
from openhealth_ml.datasets import DATASETS, GROUP, TARGET, field_labels, spec

logger = get_logger("ml.explore")

ALPHA = 0.05
NOTABLE_MISSING = 0.05
OVERLAP = 0.9  # rank correlation above which two inputs say nearly the same


def adjust(p: list[float]) -> list[float]:
    """Benjamini-Hochberg: with thirty tests, one or two would look significant by luck."""
    return stats.false_discovery_control(p).tolist() if p else []


class DatasetExplorer:
    def __init__(self, disease_id: str, df: pd.DataFrame) -> None:
        self.disease_id = disease_id
        self.df = df
        self.fields = spec(disease_id).features
        self.labels = field_labels(disease_id)
        # Repeated recordings of a person are not independent, so tests use one row per person.
        self.people = df.groupby(GROUP).median(numeric_only=True) if GROUP in df else df

    def report(self) -> dict[str, Any]:
        rows = [self._describe(f.name, self.labels[f.name], f.options is not None) for f in self.fields]
        for row, p in zip(rows, adjust([r["p"] for r in rows]), strict=True):
            row["p_adjusted"] = p
            row["differs"] = p < ALPHA
        return {
            "disease_id": self.disease_id,
            "rows": len(self.df),
            "people": len(self.people),
            "with_condition": round(float(self.people[TARGET].mean()), 4),
            "features": sorted(rows, key=lambda r: -r["separation"]),
            "overlapping": self._overlapping(),
        }

    def observations(self, report: dict[str, Any]) -> list[str]:
        """What a person should take from the numbers, in words. What was done about it is in `decisions.yaml`."""
        found = []
        features = report["features"]
        clear = [r for r in features if r["differs"]]
        found.append(f"{len(clear)} of {len(features)} inputs differ between the groups. The clearest is {features[0]['label']}.")
        if unclear := [r["label"] for r in features if not r["differs"]]:
            found.append(f"No clear difference on their own: {', '.join(unclear)}.")
        if gaps := [f"{r['label']} ({r['missing']:.0%})" for r in features if r["missing"] >= NOTABLE_MISSING]:
            found.append(f"Often missing: {', '.join(gaps)}.")
        if uneven := [r["label"] for r in features if abs(r["missing_gap"]) >= 0.1]:
            found.append(f"Missing much more often in one group, so a gap itself hints at the answer: {', '.join(uneven)}.")
        if skewed := [r["label"] for r in features if abs(r.get("skew", 0)) >= 2]:
            found.append(f"Long tails, where a log scale may help: {', '.join(skewed)}.")
        if extreme := [f"{r['label']} ({r['extreme']:.0%})" for r in features if r.get("extreme", 0) >= 0.02]:
            found.append(f"Many extreme values: {', '.join(extreme)}. Sick people do have extreme values, so none are removed.")
        if pairs := [f"{self.labels[o['a']]} and {self.labels[o['b']]}" for o in report["overlapping"]]:
            found.append(f"Nearly the same information: {'; '.join(pairs)}.")
        smaller = round(min(report["with_condition"], 1 - report["with_condition"]) * report["people"])
        if smaller / len(features) < 10:
            found.append(
                f"Only {smaller} people in the smaller group for {len(features)} inputs: a complex model would overfit easily."
            )
        if min(report["with_condition"], 1 - report["with_condition"]) < 0.2:
            found.append("The groups are very uneven, so accuracy alone would look good even for a useless model.")
        return found

    def draw(self, folder: Path) -> None:
        figures.distributions(self.people, self.fields, self.labels, folder / "distributions.png")
        numeric = [f for f in self.fields if f.options is None]
        rho = self.people[[f.name for f in numeric]].corr("spearman")
        figures.correlation(rho, [self.labels[f.name] for f in numeric], folder / "correlation.png")

    def _describe(self, name: str, label: str, categorical: bool) -> dict[str, Any]:
        ill, well = (self.people.loc[self.people[TARGET] == t, name] for t in (1, 0))
        row: dict[str, Any] = {
            "name": name,
            "label": label,
            "missing": round(float(self.df[name].isna().mean()), 4),
            # Values missing more often in one group would let a model learn who was tested, not who is ill.
            "missing_gap": round(float(ill.isna().mean() - well.isna().mean()), 4),
        }
        ill, well = ill.dropna(), well.dropna()
        if categorical:
            table = pd.crosstab(self.people[TARGET], self.people[name])
            chi2, p, _, expected = stats.chi2_contingency(table)
            if table.shape == (2, 2) and expected.min() < 5:
                p = stats.fisher_exact(table).pvalue
            strength = float(np.sqrt(chi2 / (table.to_numpy().sum() * max(min(table.shape) - 1, 1))))
            return row | {"test": "chi-squared", "p": float(p), "separation": round(strength, 3)}
        # Lab values are skewed, so compare ranks rather than means.
        u, p = stats.mannwhitneyu(ill, well)
        auc = float(u / (len(ill) * len(well)))
        low, high = self.df[name].quantile([0.25, 0.75])
        outside = ~self.df[name].dropna().between(low - 3 * (high - low), high + 3 * (high - low))
        return row | {
            "test": "Mann-Whitney U",
            "p": float(p),
            "separation": round(abs(2 * auc - 1), 3),  # 0: no difference, 1: no overlap between the groups
            "median_with": round(float(ill.median()), 4),
            "median_without": round(float(well.median()), 4),
            "skew": round(float(self.df[name].skew()), 2),
            "extreme": round(float(outside.mean()), 4),
        }

    def _overlapping(self) -> list[dict[str, Any]]:
        names = [f.name for f in self.fields if f.options is None]
        rho = self.people[names].corr("spearman").abs()
        pairs = [(a, b, float(rho.loc[a, b])) for i, a in enumerate(names) for b in names[i + 1 :]]
        return [{"a": a, "b": b, "rho": round(r, 3)} for a, b, r in sorted(pairs, key=lambda x: -x[2]) if r >= OVERLAP]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disease", choices=DATASETS)
    args = parser.parse_args()
    explorer = DatasetExplorer(args.disease, pd.read_csv(Path("data/processed") / f"{args.disease}.csv"))
    report = explorer.report()
    report["observations"] = explorer.observations(report)
    out = Path("reports") / args.disease / "data"
    explorer.draw(out)
    (out / "eda.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    unclear = [r["name"] for r in report["features"] if not r["differs"]]
    gaps = [r["name"] for r in report["features"] if abs(r["missing_gap"]) > 0.1]
    logger.info(
        "Dataset explored",
        extra={"disease": args.disease, "no_difference": unclear, "overlapping": len(report["overlapping"]), "missing_gap": gaps},
    )


if __name__ == "__main__":
    run(main)
