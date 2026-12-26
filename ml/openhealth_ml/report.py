"""Writes one report per model, from the data to the limits, and an index of all of them.

Every number comes from the files the pipeline produced; only `decisions.yaml` is written by hand. The order follows model
cards (Mitchell et al. 2019) and the topics TRIPOD+AI asks for in clinical prediction models.
"""

import argparse
import json
from itertools import count
from pathlib import Path
from typing import Any

import yaml
from app.core.logging import get_logger
from app.detectors.derived import DERIVED

from openhealth_ml import figures
from openhealth_ml.cli import run
from openhealth_ml.datasets import DATASETS, field_labels, spec
from openhealth_ml.measures import MEASURES
from openhealth_ml.photo_playbook import APPROACHES as PHOTO_APPROACHES
from openhealth_ml.photos import ALBUMS
from openhealth_ml.playbook import APPROACHES
from openhealth_ml.promote import MODELS, QualityGates
from openhealth_ml.signals import SIGNALS

logger = get_logger("ml.report")

REPORTS = Path("reports")
REGISTRY = Path("../Artifacts/registry")
FRONT_PAGE = Path("../README.md")
#: The part of the front page that is written here.
START, END = "<!-- results: written by openhealth_ml.report index -->\n", "<!-- end of results -->"
NAMES = {
    "roc_auc": "ROC AUC",
    "pr_auc": "PR AUC",
    "sensitivity": "Sensitivity (cases caught)",
    "specificity": "Specificity (healthy cleared)",
    "ppv": "PPV (flagged people who have it)",
    "npv": "NPV (cleared people who are healthy)",
    "f1": "F1",
    "accuracy": "Accuracy",
    "brier": "Brier score (0 is perfect)",
    "brier_skill": "Brier skill (0 is guessing)",
    "stretch_sensitivity": "Unusual recordings that were flagged",
    "stretch_specificity": "Usual recordings that were cleared",
    "mean_iou": "Box overlap (IoU)",
    "located": "Slices marked in the right place",
    "healthy_left_clear": "Healthy scans without any mark",
    "patients_found": "Patients whose finding was marked",
    "videos_found": "Polyp videos where something was marked",
    "false_tracks_per_scan": "False findings per scan",
    "false_boxes_per_image": "False boxes per image",
    "malignant_caught": "Malignant lumps called malignant",
    "benign_cleared": "Benign lumps not called malignant",
}


def table(header: list[str], rows: list[list[Any]]) -> list[str]:
    def cell(value: Any) -> str:
        return str(value).replace("|", "\\|")

    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return [*lines, *("| " + " | ".join(map(cell, r)) + " |" for r in rows), ""]


def bullets(items: list[str]) -> list[str]:
    return [*(f"- {i}" for i in items), ""]


def measures_table(e: dict[str, Any]) -> list[str]:
    """Every measure that is logged, what it is for, and whether it has a say."""
    rows = []
    for m in MEASURES:
        ci = e["ci95"].get(m.key)
        rows.append([m.name, f"{e[m.key]:.3f}", f"{ci[0]:.3f} to {ci[1]:.3f}" if ci else "", m.answers, m.role])
    return table(["Measure", "Value", "95% interval", "What it answers", "Role"], rows)


def side_by_side(rows: dict[str, dict[str, Any]], names: dict[str, str]) -> list[str]:
    """The best model of each approach on the same unseen people."""
    keys = ("brier", "roc_auc", "sensitivity", "specificity", "ppv", "f1", "accuracy", "net_benefit", "calibration_slope")
    title = {m.key: m.name for m in MEASURES}
    body = [[f"{k} ({names[k].lower()})" if k in names else k, r["model"], *(f"{r[m]:.3f}" for m in keys)] for k, r in rows.items()]
    return table(["Approach", "Best model", *(title[k] for k in keys)], body)


def picks(best: dict[str, list[str]]) -> list[str]:
    lines = [f"**{m.name}** would pick {' or '.join(best[m.key])}." for m in MEASURES if len(best[m.key]) < 3]
    return ["What each measure would have picked, looking only at these unseen people:", "", *bullets(lines)]


def against_usual(rows: dict[str, dict[str, Any]], path: Path) -> list[str]:
    """A chart of how far each approach moved ROC AUC."""
    drawn = [
        {"option": "Against the usual approach", "model": "", "dataset": k, "gain": g["roc_auc_gain"],
         "low": g["roc_auc_gain_ci95"][0], "high": g["roc_auc_gain_ci95"][1]}
        for k, r in rows.items() if (g := r["against_usual"])
    ]  # fmt: skip
    if not drawn:
        return []
    figures.gains(drawn, {r["dataset"]: r["dataset"] for r in drawn}, path)
    return ["![Change in ROC AUC against the usual approach](approaches.png)", ""]


class ModelReport:
    def __init__(self, disease_id: str, params: dict, decisions: dict) -> None:
        self.disease_id = disease_id
        self.folder = REPORTS / disease_id
        self.manifest = json.loads((Path("models") / disease_id / "manifest.json").read_text())
        self.evaluation = self.manifest["evaluation"]
        self.clinical = disease_id in DATASETS
        self.params = params
        self.decisions = [
            *decisions["clinical" if self.clinical else "signals" if disease_id in SIGNALS else "images"],
            *decisions.get(disease_id, []),
        ]
        self.gates = QualityGates(params).check(self.evaluation, None, disease_id)
        self.name = spec(disease_id).name

    @property
    def passed(self) -> bool:
        return all(g["passed"] for g in self.gates)

    def write(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        parts = [self._summary(), self._data()]
        parts += [self._explored()] if self.clinical else []
        parts += [self._decided(), self._model(), self._results(), self._gate(), self._limits(), self._reproduce()]
        lines = [line for part in parts for line in part]
        number = count(1)
        text = "\n".join(f"## {next(number)}. {line[3:]}" if line.startswith("## ") else line for line in lines).rstrip() + "\n"
        (self.folder / "README.md").write_text(text, encoding="utf8", newline="\n")

    def _summary(self) -> list[str]:
        verdict = "passed its quality gates" if self.passed else "**failed its quality gates, so it is switched off in the app**"
        return [
            f"# {self.name}: model report",
            "",
            spec(self.disease_id).description,
            "",
            f"Version `{self.manifest['version']}`, {self.manifest['algorithm'].replace('_', ' ')}, {verdict}.",
            "",
            "**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.",
            "",
        ]

    def _data(self) -> list[str]:
        d = self.manifest["data"]
        size = f"{d['rows']:,} rows" if self.clinical else f"{d['rows']:,} images"
        if d["people"] != d["rows"]:
            by_person = self.clinical or "patients_found" in self.evaluation
            size += f" from {d['people']:,} {'people' if by_person else 'groups of near copies'}"
        rows = [["Source", f"[{d['title']}]({d['url']})"], ["Who", d["population"]], ["Size", size]]
        if "positive_rate" in d:
            rows.append(["With the condition", f"{d['positive_rate']:.0%} of rows"])
        rows.append(["Fingerprint", f"`{d['sha256'][:16]}`"])
        lines = ["## Data", "", *table(["", ""], rows)]
        if self.clinical:
            lines += [
                "The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, "
                "a code is unknown, a class is absent, or rows are duplicated.",
                "",
            ]
        return lines

    def _explored(self) -> list[str]:
        eda = json.loads((self.folder / "data" / "eda.json").read_text(encoding="utf8"))
        labels = field_labels(self.disease_id)
        rows = []
        for r in eda["features"]:
            p = "< 0.001" if r["p_adjusted"] < 0.001 else f"{r['p_adjusted']:.3f}"
            medians = [f"{r[k]:g}" if k in r else "" for k in ("median_with", "median_without")]
            rows.append(
                [labels[r["name"]], f"{r['separation']:.2f}", p, *medians, f"{r['missing']:.0%}", r.get("skew", ""), r["test"]]
            )
        header = ["Input", "Separation", "Adjusted p", "Median with", "Median without", "Missing", "Skew", "Test"]
        return [
            "## What the data shows",
            "",
            *bullets(eda["observations"]),
            "![Distribution of every input, by condition](data/distributions.png)",
            "",
            "Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.",
            "",
            *table(header, rows),
            "Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). "
            "P-values are adjusted for testing many inputs (Benjamini-Hochberg).",
            "",
            "![Rank correlation between inputs](data/correlation.png)",
            "",
        ]

    def _decided(self) -> list[str]:
        rows = [[d["saw"], d["did"], d["result"]] for d in self.decisions]
        return ["## Decisions", "", *table(["What we saw", "What we did", "Result"], rows)]

    def _model(self) -> list[str]:
        lines = ["## Model", ""]
        if not self.clinical:
            settings = self.params["images"].get(self.disease_id) or self.params["vision"] | self.params["vision_for"].get(
                self.disease_id, {}
            )
            rows = [[k.replace("_", " "), settings[k]] for k in ("base_model", "image_size", "batch", "epochs", "patience")]
            return [*lines, *table(["Setting", "Value"], rows), f"Boxes scoring {self.manifest['threshold']} or more are shown.", ""]
        e = self.evaluation
        lines += [
            "The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:",
            "",
            *bullets(e["notes"]),
        ]
        rows = []
        for t in sorted(e["tried"], key=lambda t: t["best"]):
            settings = t["settings"] if isinstance(t["settings"], str) else ", ".join(f"{k} {v}" for k, v in t["settings"].items())
            name = t["algorithm"].replace("_", " ")
            best = ", ".join([*t["preparation"], settings])
            rows.append([t["approach"], name, t["settings_tried"], f"{t['standard']:.4f}", f"{t['best']:.4f}", best])
        lines += table(
            ["Approach", "Algorithm", "Versions tried", "Brier, standard settings", "Brier, best version", "Best version"], rows
        )
        lines += ["Brier score: lower is better. These scores picked the winner, so they are slightly too good.", ""]
        if len(e["approaches"]) > 1:
            lines += ["### Approaches compared", "", "The best model of each approach, scored on the same unseen people:", ""]
            named = {k: r | {"model": r["algorithm"].replace("_", " ")} for k, r in e["approaches"].items()}
            lines += [*side_by_side(named, APPROACHES), *against_usual(e["approaches"], self.folder / "approaches.png")]
            lines += picks(e["best_by_measure"])
        if made := [[d.name, d.why] for d in DERIVED.get(self.disease_id, [])]:
            lines += ["Ratios that were tried:", "", *table(["Input", "Why"], made)]
        g = e["playbook"]
        low, high = g["brier_gain_ci95"]
        effect = "was clearly better" if low > 0 else "was clearly worse" if high < 0 else "made no clear difference"
        verdict = "so the tuned model is used" if low > 0 else "so the simple model with standard settings is used"
        lines += [
            f"**Did it pay off?** On unseen people the playbook's choice {effect}: the Brier score improved by {g['brier_gain']:+.4f} "
            f"(95% interval {low:+.4f} to {high:+.4f}) and ROC AUC changed by {g['roc_auc_gain']:+.3f}, {verdict}.",
            "",
            f"People with a predicted probability of {self.manifest['threshold']:.0%} or more are flagged. The cut-off aims to catch "
            f"{self.params['target_sensitivity']:.0%} of cases.",
            "",
        ]
        return lines

    def _results(self) -> list[str]:
        e = self.evaluation
        if self.clinical:
            lines = ["## Results", "", f"{e['method']}.", "", *measures_table(e)]
            return [*lines, *self._clinical_results()]
        rows = []
        for key, name in NAMES.items():
            if key in e:
                ci = e["ci95"].get(key)
                rows.append([name, f"{e[key]:.3f}", f"{ci[0]:.3f} to {ci[1]:.3f}" if ci else ""])
        lines = ["## Results", "", f"{e['method']}.", "", *table(["Measure", "Value", "95% interval"], rows)]
        if "tested" in e:
            lines += [f"Test images: {', '.join(f'{n} {k}' for k, n in e['tested'].items())}.", ""]
        if e.get("videos"):
            rows = [[i, v["label"], v["frames"], v["tracks"]] for i, v in enumerate(e["videos"], start=1)]
            lines += ["The videos have no marked positions, so the marks in them could not be checked one by one.", ""]
            lines += table(["Test video", "Shows", "Frames read", "Marks followed"], rows)
        return lines

    def _clinical_results(self) -> list[str]:
        e, lines = self.evaluation, []
        figures.performance(e, self.folder / "performance.png")
        figures.importance(e["importance"], field_labels(self.disease_id), self.folder / "importance.png")
        c = e["confusion"]
        lines += table(
            ["", "Flagged", "Cleared"],
            [["Has it", c["true_positive"], c["false_negative"]], ["Healthy", c["false_positive"], c["true_negative"]]],
        )
        lines += ["![ROC curve and calibration](performance.png)", ""]
        lines += ["PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.", ""]
        lines += ["![Importance of each input](importance.png)", ""]
        if e["by_sex"]:
            keys = ("roc_auc", "sensitivity", "specificity")
            rows = [[g["name"], g["n"], *(f"{g[k]:.3f}" for k in keys)] for g in e["by_sex"]]
            lines += table(["Group", "People", "ROC AUC", "Sensitivity", "Specificity"], rows)
        return lines

    def _gate(self) -> list[str]:
        rows = []
        for g in self.gates:
            kind, metric = g["name"].split("_", 1)
            limit = f"{'at least' if kind == 'min' else 'at most'} {g['limit']}"
            rows.append([NAMES.get(metric, metric), limit, f"{g['value']:.3f}", "passed" if g["passed"] else "**failed**"])
        return ["## Quality gates", "", *table(["Measure", "Needed", "Got", ""], rows)]

    def _limits(self) -> list[str]:
        return ["## Limits", "", *bullets(self.manifest["data"]["caveats"])]

    def _reproduce(self) -> list[str]:
        stage = "report" if self.clinical else "image-report"
        return ["## Rebuild", "", "```bash", f"cd ml && dvc repro {stage}@{self.disease_id}", "```"]


class PhotoReport(ModelReport):
    """The same report for a model that sorts pictures into kinds."""

    def _data(self) -> list[str]:
        d, e = self.manifest["data"], self.evaluation
        rows = [
            ["Source", f"[{d['title']}]({d['url']})"],
            ["Who", d["population"]],
            ["Size", f"{d['rows']:,} pictures of {d['people']:,} {d['group']}"],
            ["To be flagged", f"{d['positive_rate']:.0%} of pictures"],
            ["Fingerprint", f"`{d['sha256'][:16]}`"],
        ]
        lines = ["## Data", "", *table(["", ""], rows)]
        names = {k["key"]: k for k in self.manifest["kinds"]}
        kinds = [
            [k["name"], "yes" if k["flagged"] else "no", e["profile"]["kinds"].get(key, 0), e["tested"][key]]
            for key, k in names.items()
        ]
        lines += table(["Kind", "Flagged", "Pictures to learn from", "Pictures in the test"], kinds)
        lines += ["## What the data shows", "", "The trainer looked at the pictures and chose by itself which topics apply:", ""]
        return [
            *lines,
            *table(["Topic", "Applies", "Why"], [[t["topic"], "yes" if t["applies"] else "no", t["why"]] for t in e["topics"]]),
        ]

    def _model(self) -> list[str]:
        e, recipe = self.evaluation, self.manifest["choice"]
        lines = [
            "## Model",
            "",
            f"{len(e['trials'])} short runs, each on part of the pictures. They only choose what gets trained in full:",
            "",
        ]
        rows = []
        for t in sorted(e["trials"], key=lambda t: t["held_back"]["brier"]):
            r = t["recipe"]
            rest = [f"variation {r['variation']}", f"learning rate {r['learning_rate']:g}", f"weight decay {r['weight_decay']:g}"]
            rest += [f"smoothing {r['smoothing']:g}"] if r["smoothing"] else []
            rest += ["light evened out"] if r["even_light"] else []
            rows.append(
                [
                    r["approach"],
                    r["network"],
                    r["size"],
                    ", ".join(rest),
                    f"{t['held_back']['brier']:.4f}",
                    f"{t['held_back']['roc_auc']:.3f}",
                ]
            )
        lines += table(["Approach", "Network", "Pixels", "Settings", "Brier, held-back people", "ROC AUC, held-back people"], rows)
        lines += [
            "### Approaches compared",
            "",
            "The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain "
            f"network without any tuning. The held-back people had already picked **{self.manifest['way']}** before this test:",
            "",
        ]
        finals = {k: r["test"] | {"model": f"{r['recipe']['network']}, {r['recipe']['size']} px", "against_usual": r["against_usual"]}
                  for k, r in e["finals"].items()}  # fmt: skip
        held = [[k, f"{r['held_back']['brier']:.4f}", f"{r['held_back']['roc_auc']:.3f}"] for k, r in e["finals"].items()]
        lines += table(["Approach", "Brier, held-back people", "ROC AUC, held-back people"], held)
        lines += [
            *side_by_side(finals, PHOTO_APPROACHES),
            *against_usual(finals, self.folder / "approaches.png"),
            *picks(e["best_by_measure"]),
        ]
        cut, aim = self.manifest["threshold"], self.params["target_sensitivity"]
        lines += [
            f"In use: {recipe['network']}, {recipe['size']} pixels, approach `{self.manifest['way']}`. Pictures with a probability of "
            f"{cut:.0%} or more are flagged. The cut-off aims to catch {aim:.0%}.",
            "",
        ]
        return lines

    def _results(self) -> list[str]:
        e = self.evaluation
        names = {k["key"]: k["name"] for k in self.manifest["kinds"]}
        lines = ["## Results", "", f"{e['method']}.", "", *measures_table(e)]
        c = e["confusion"]
        lines += table(["", "Flagged", "Cleared"], [["Should be flagged", c["true_positive"], c["false_negative"]],
                                                    ["Should not", c["false_positive"], c["true_negative"]]])  # fmt: skip
        figures.performance(e, self.folder / "performance.png")
        lines += ["![ROC curve and calibration](performance.png)", "", "### Kind by kind", ""]
        lines += [
            f"The exact kind was right for {e['kind_right']:.0%} of pictures. ROC AUC averaged over kinds: {e['kind_auc']:.3f}.",
            "",
        ]
        rows = [[names[k], e["tested"][k], f"{v:.0%}"] for k, v in e["kind_flagged"].items()]
        lines += table(["Kind", "Test pictures", "Flagged"], rows)
        keys = list(names)
        rows = [[f"**{names[k]}**", *e["kind_confusion"][i]] for i, k in enumerate(keys)]
        return [*lines, "Rows are the truth, columns the model's first guess:", "", *table(["", *(names[k] for k in keys)], rows)]

    def _reproduce(self) -> list[str]:
        return ["## Rebuild", "", "```bash", f"cd ml && dvc repro photo-report@{self.disease_id}", "```"]


class SignalReport(ModelReport):
    """The same report for a model that reads recordings."""

    def _data(self) -> list[str]:
        d, e = self.manifest["data"], self.evaluation
        piece = self.manifest["piece"]
        rows = [
            ["Source", f"[{d['title']}]({d['url']})"],
            ["Who", d["population"]],
            ["Size", f"{d['rows']:,} {piece}s from {d['people']:,} {d['group']}"],
            ["Unusual", f"{d['positive_rate']:.0%} of {piece}s"],
            ["Fingerprint", f"`{d['sha256'][:16]}`"],
        ]
        kinds = [[k["name"], "yes" if k["flagged"] else "no", k["tested"], f"{k['marked']:.0%}"] for k in e["by_kind"]]
        return ["## Data", "", *table(["", ""], rows), *table(["Kind", "Should be marked", "In the test", "Marked"], kinds)]

    def _model(self) -> list[str]:
        e, piece = self.evaluation, self.manifest["piece"]
        rows = [[t["algorithm"].replace("_", " "), f"{t['brier']:.4f}", f"{t['roc_auc']:.3f}"] for t in e["tried"]]
        return [
            "## Model",
            "",
            f"The recording is cut into {piece}s. Each one is measured by the same code in training and in the app, and judged by the "
            "model. These scores come from training people who were held back in turn:",
            "",
            *table(["Algorithm", "Brier", "ROC AUC"], rows),
            f"A {piece} is marked from a probability of {self.manifest['piece_threshold']:.0%}. The whole recording is flagged when "
            f"{self.manifest['threshold']:.1%} of its {piece}s or more are marked. Both limits were set on training people.",
            "",
        ]

    def _results(self) -> list[str]:
        e, piece = self.evaluation, self.manifest["piece"]
        lines = ["## Results", "", f"{e['method']}. Measured per {piece}:", "", *measures_table(e)]
        figures.performance(e, self.folder / "performance.png")
        c, n = e["confusion"], e["stretches"]
        lines += table(["", "Marked", "Not marked"], [["Unusual", c["true_positive"], c["false_negative"]],
                                                      ["Usual", c["false_positive"], c["true_negative"]]])  # fmt: skip
        return [
            *lines,
            "![ROC curve and calibration](performance.png)",
            "",
            "### Whole recordings",
            "",
            *bullets([
                f"{e['stretch_sensitivity']:.0%} of the {n['unusual']} unusual test recordings were flagged.",
                f"{e['stretch_specificity']:.0%} of the {n['usual']} usual ones were cleared.",
                f"{e['pieces_found']:.1%} of all true {piece}s were found in the first place.",
            ]),
        ]  # fmt: skip

    def _reproduce(self) -> list[str]:
        return ["## Rebuild", "", "```bash", f"cd ml && dvc repro signal-report@{self.disease_id}", "```"]


def report_for(disease_id: str, params: dict, decisions: dict) -> ModelReport:
    kind = PhotoReport if disease_id in ALBUMS else SignalReport if disease_id in SIGNALS else ModelReport
    return kind(disease_id, params, decisions)


def index(reports: list[ModelReport]) -> str:
    rows = []
    for r in reports:
        e = r.evaluation
        algorithm = r.manifest["algorithm"].replace("_", " ")
        main = f"ROC AUC {e['roc_auc']:.3f}" if "roc_auc" in e else f"box overlap {e['mean_iou']:.2f}"
        status = "passed" if r.passed else "failed"
        rows.append([f"[{r.name}]({r.disease_id}/README.md)", algorithm, main, f"{e['sensitivity']:.1%}",
                     f"{e['specificity']:.1%}", status])  # fmt: skip
    header = ["Condition", "Model", "Main measure", "Catches", "Clears", "Gates"]
    lines = [
        "# Model reports",
        "",
        "Generated by `dvc repro`. How they are made: [ml/README.md](../README.md).",
        "",
        *table(header, rows),
    ]
    return "\n".join(lines).rstrip() + "\n"


def on_duty(disease_id: str) -> dict[str, Any] | None:
    """The manifest of the version the app serves, if it serves one."""
    champion = REGISTRY / disease_id / "champion.json"
    if not champion.exists():
        return None
    version = json.loads(champion.read_text(encoding="utf8"))["version"]
    return json.loads((champion.parent / version / "manifest.json").read_text(encoding="utf8"))


def share(part: float) -> str:
    return "over 99%" if 0.995 <= part < 1 else f"{part:.0%}"


def front_page(text: str, reports: list[ModelReport]) -> str:
    """The front page with its results from head to toe: what is served first, then what failed its gates."""
    rows, off = [], []
    for r in sorted(reports, key=lambda r: spec(r.disease_id).height):
        served = on_duty(r.disease_id)
        e = (served or r.manifest)["evaluation"]
        row = [f"[{r.name}](ml/reports/{r.disease_id}/README.md)", share(e["sensitivity"]), share(e["specificity"])]
        if served:
            rows.append([*row, "on"])
        else:
            names = [g["name"].removeprefix("min_").removeprefix("max_").replace("_", " ") for g in r.gates if not g["passed"]]
            missed = ", ".join(names).replace("roc auc", "ROC AUC")
            off.append([*row, f"off, missed its limit for {missed}"])
    before, rest = text.split(START)
    after = rest.split(END)[1]
    head = f"{len(rows)} conditions have a working model. {len(off)} more were trained and stay off.\n"
    body = "\n".join([head, *table(["Condition", "Ill, found", "Healthy, cleared", "In the app"], [*rows, *off])]).rstrip()
    return f"{before}{START}\n{body}\n\n{END}{after}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disease", choices=[*MODELS, "index"], help="one model, or the index of all of them")
    args = parser.parse_args()
    params = yaml.safe_load(Path("params.yaml").read_text())
    decisions = yaml.safe_load(Path("decisions.yaml").read_text(encoding="utf8"))
    if args.disease == "index":
        trained = [report_for(d, params, decisions) for d in MODELS if (Path("models") / d / "manifest.json").exists()]
        (REPORTS / "README.md").write_text(index(trained), encoding="utf8", newline="\n")
        FRONT_PAGE.write_text(front_page(FRONT_PAGE.read_text(encoding="utf8"), trained), encoding="utf8", newline="\n")
        logger.info("Index written", extra={"models": len(trained)})
        return
    report = report_for(args.disease, params, decisions)
    report.write()
    logger.info("Report written", extra={"disease": args.disease, "gates_passed": report.passed})


if __name__ == "__main__":
    run(main)
