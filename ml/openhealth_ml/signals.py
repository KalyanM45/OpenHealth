"""Models that read a recording over time: a heart trace beat by beat, a brain trace second by second.

    python -m openhealth_ml.signals arrhythmia

Recordings are cut into stretches as long as the app accepts, and read by the same code that serves the model. People are split
once. The training people choose the model and set both cut-offs, by cross-validation. The test people are scored once.
"""

import argparse
import csv
import hashlib
import io
import pickle
import re
import shutil
import zipfile
from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import sklearn
import yaml
from app.core.logging import get_logger
from app.detectors.base import describe_trace
from app.monitoring.drift import profile
from app.signals.readers import READERS
from app.signals.recording import Recording
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from openhealth_ml.cli import run
from openhealth_ml.ingest import fetch
from openhealth_ml.photos import DATA, KAGGLE, Kind
from openhealth_ml.tracking import RunTracker
from openhealth_ml.train import curves, evaluate

logger = get_logger("ml.signals")

STRETCH = 120.0  # seconds
UNSURE = -1


@dataclass(frozen=True)
class Stretch:
    person: str
    name: str
    side: str
    recording: Recording
    truth: Any  # what `Source.judge` needs to label the pieces


# The label codes of the MIT file format that stand for a beat.
CODES = {
    1: "N",
    2: "L",
    3: "R",
    4: "a",
    5: "V",
    6: "F",
    7: "J",
    8: "A",
    9: "S",
    10: "E",
    11: "j",
    12: "/",
    13: "Q",
    25: "B",
    34: "e",
    38: "f",
}


def first_lead(blob: bytes) -> np.ndarray:
    """The first of two channels packed as 12-bit pairs into three bytes (MIT format 212)."""
    b = np.frombuffer(blob[: len(blob) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int32)
    value = b[:, 0] | ((b[:, 1] & 0x0F) << 8)
    return np.where(value > 2047, value - 4096, value).astype(np.float32)


def beat_marks(blob: bytes) -> list[tuple[int, str]]:
    """(position, letter) of every beat in an MIT annotation file: 6 bits of code and 10 bits of distance per entry."""
    words = np.frombuffer(blob[: len(blob) // 2 * 2], "<u2").tolist()
    out, at, i = [], 0, 0
    while i < len(words) and words[i]:
        code, step = words[i] >> 10, words[i] & 1023
        i += 1
        if code == 59:  # a long gap, in the next two words
            at += (words[i] << 16 | words[i + 1]) if words[i] < 32768 else (words[i] << 16 | words[i + 1]) - (1 << 32)
            i += 2
        elif code == 63:  # a note, with its length in bytes
            i += (step + 1) // 2
        elif code < 50:
            at += step
            if code in CODES:
                out.append((at, CODES[code]))
    return out


class Source(ABC):
    title: ClassVar[str]
    url: ClassVar[str]
    archive: ClassVar[tuple[str, str]]
    kinds: ClassVar[tuple[Kind, ...]]
    population: ClassVar[str]
    caveats: ClassVar[tuple[str, ...]]
    person: ClassVar[str] = "people"

    @abstractmethod
    def stretches(self, archive: zipfile.ZipFile, seed: int) -> Iterator[Stretch]: ...

    @abstractmethod
    def judge(self, stretch: Stretch, pieces: np.ndarray, rate: int) -> tuple[np.ndarray, int]:
        """The kind of every piece, and how many true pieces were never found."""


class HeartRhythm(Source):
    title = "MIT-BIH Arrhythmia and Supraventricular Arrhythmia Databases (Moody and Mark 2001, Greenwald 1990)"
    url = "https://physionet.org/content/svdb/1.0.0/"
    archive = (f"{KAGGLE}/mondejar/mitbih-database", "1c9a777066ba776393e03befbabf5b206fb3a4b69ee6f9d6765d781ebdfc820c")
    kinds = (
        Kind("usual", "Usual beat", False),
        Kind("upper", "Extra beat, upper heart", True),
        Kind("lower", "Extra beat, lower heart", True),
    )
    population = "121 half-hour heart recordings made in Boston, with every beat labelled"
    caveats = (
        "Many of the people were chosen because their rhythm was unusual. In the general public more of its marks would be wrong.",
        "It marks single extra beats. It does not name rhythms such as atrial fibrillation, and cannot see a heart attack.",
        "Extra beats from the upper heart are easily missed, because they often look like usual ones that come early.",
        "People with a pacemaker were left out.",
    )
    person = "recordings"
    # 102, 104, 107 and 217 have a pacemaker. 202 is the same man as 201.
    FIRST = (
        "100 101 103 105 106 108 109 111 112 113 114 115 116 117 118 119 121 122 123 124 200 201 203 205 207 208 209 210 212 213 "
        "214 215 219 220 221 222 223 228 230 231 232 233 234"
    ).split()
    # The usual grouping of the labels (AAMI EC57). A fusion of two beats counts as one from the lower heart.
    GROUPS: ClassVar[dict[str, int]] = {**dict.fromkeys("NLRejB", 0), **dict.fromkeys("AaJS", 1), **dict.fromkeys("VEF", 2)}
    BEATS = "NLRBejAaJSVEFfQ/"
    SECOND = "https://physionet-open.s3.amazonaws.com/svdb/1.0.0"
    SUMS = "59791a754f68ac6889424a22aced4bffc90b6d03389f9f49ae95b6e345be3552"
    TEST = 28  # recordings of the second database

    def stretches(self, archive: zipfile.ZipFile, seed: int) -> Iterator[Stretch]:
        names = {Path(n).name: n for n in archive.namelist()}
        for person in self.FIRST:
            with archive.open(names[f"{person}.csv"]) as fh:
                header = fh.readline().decode()
                lead = max(1, [h.strip("'\" \r\n") for h in header.split(",")].index("MLII") if "MLII" in header else 1)
                values = np.loadtxt(fh, delimiter=",", usecols=lead, dtype=np.float32)
            text = archive.read(names[f"{person}annotations.txt"]).decode()
            found = re.findall(r"^\s*\S+\s+(\d+)\s+(\S)", text, re.MULTILINE)
            yield from self._cut(person, "train", values, 360, [(int(at), k) for at, k in found])

        folder = DATA / "raw" / "svdb"
        fetch(f"{self.SECOND}/SHA256SUMS.txt", self.SUMS, folder / "SHA256SUMS.txt")
        lines = [line.split() for line in (folder / "SHA256SUMS.txt").read_text().splitlines()]
        sums = {name.lstrip("*"): digest for digest, name in lines}
        people = sorted(n.removesuffix(".atr") for n in sums if n.endswith(".atr"))
        test = set(np.random.default_rng(seed).permutation(people)[: self.TEST])
        for person in people:
            for end in ("dat", "atr"):
                fetch(f"{self.SECOND}/{person}.{end}", sums[f"{person}.{end}"], folder / f"{person}.{end}")
            values, marks = first_lead((folder / f"{person}.dat").read_bytes()), beat_marks((folder / f"{person}.atr").read_bytes())
            yield from self._cut(person, "test" if person in test else "train", values, 128, marks)

    def _cut(self, person: str, side: str, values: np.ndarray, rate: int, marks: list[tuple[int, str]]) -> Iterator[Stretch]:
        marks = [(at, k) for at, k in marks if k in self.BEATS]
        at = np.array([a for a, _ in marks])
        kind = np.array([self.GROUPS.get(k, UNSURE) for _, k in marks])
        step = int(STRETCH * rate)
        for number, start in enumerate(range(0, len(values) - step + 1, step)):
            here = (at >= start) & (at < start + step)
            truth = (at[here] - start) / rate, kind[here]
            yield Stretch(person, f"{person}-{number}", side, Recording(values[start : start + step], rate), truth)

    def judge(self, stretch: Stretch, pieces: np.ndarray, rate: int) -> tuple[np.ndarray, int]:
        times, kinds = stretch.truth
        middle = (pieces[:, 0] / rate) + 0.1
        out = np.full(len(pieces), UNSURE)
        if not len(times) or not len(pieces):
            return out, len(times)
        near = np.abs(times[None] - middle[:, None]).argmin(axis=1)
        close = np.abs(times[near] - middle) <= 0.15
        out[close] = kinds[near[close]]
        inside = (times > 0.4) & (times < stretch.recording.seconds - 0.6)
        missed = inside & (np.abs(times[:, None] - middle[None]).min(axis=1) > 0.15)
        return out, int(missed.sum())


class Seizure(Source):
    title = "Epileptic seizure EEG (Andrzejak et al. 2001)"
    url = "https://doi.org/10.1103/PhysRevE.64.061907"
    archive = (
        f"{KAGGLE}/harunshimanto/epileptic-seizure-recognition",
        "be694ceeae69166ae07aadd38ca0af593d6c513adbcf7633ff3241f958f661ab",
    )
    kinds = (Kind("quiet", "No seizure", False), Kind("seizure", "Seizure", True))
    population = "500 short recordings from 10 people in Bonn, Germany: 5 healthy, 5 with epilepsy"
    caveats = (
        "Only 10 people, and the data does not say who is who. The same people are in training and test, so new people will do worse.",
        "The seizures were recorded with electrodes inside the skull. A normal EEG from the scalp is weaker and noisier.",
        "Recordings with movement or a loose electrode were removed from the data, and may be mistaken for a seizure.",
    )
    person = "recordings"
    RATE = 178

    def stretches(self, archive: zipfile.ZipFile, seed: int) -> Iterator[Stretch]:
        rows: dict[str, dict[int, list[str]]] = defaultdict(dict)
        with archive.open(archive.namelist()[0]) as fh:
            table = csv.reader(io.TextIOWrapper(fh))
            next(table)
            for first, *rest in table:  # "X21.V1.791" is second 21 of recording V1.791
                second, name = first.split(".", 1)
                rows[name][int(second[1:])] = rest
        rng = np.random.default_rng(seed)
        names = {ill: sorted(n for n, r in rows.items() if (next(iter(r.values()))[-1] == "1") == ill) for ill in (False, True)}
        test = {n for some in names.values() for n in rng.permutation(some)[: len(some) // 5]}
        for name in sorted(rows):
            values = np.array([v for s in sorted(rows[name]) for v in rows[name][s][:-1]], dtype=np.float32)
            ill = rows[name][min(rows[name])][-1] == "1"
            yield Stretch(name, name, "test" if name in test else "train", Recording(values, self.RATE), int(ill))

    def judge(self, stretch: Stretch, pieces: np.ndarray, rate: int) -> tuple[np.ndarray, int]:
        return np.full(len(pieces), stretch.truth), 0


SIGNALS: dict[str, type[Source]] = {"arrhythmia": HeartRhythm, "epilepsy": Seizure}


def candidates(seed: int) -> dict[str, Any]:
    return {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)),
        "random_forest": RandomForestClassifier(
            120, min_samples_leaf=5, max_features="sqrt", max_samples=0.3, n_jobs=4, random_state=seed
        ),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.06, max_leaf_nodes=15, l2_regularization=1.0, random_state=seed
        ),
    }


@dataclass(frozen=True)
class Part:
    """Everything known about the pieces on one side of the split."""

    x: np.ndarray
    kind: np.ndarray
    person: np.ndarray
    stretch: np.ndarray
    missed: int

    @property
    def ill(self) -> np.ndarray:
        return (self.kind > 0).astype(int)


class SignalTrainer:
    def __init__(self, disease_id: str, params: dict) -> None:
        self.disease_id, self.params, self.seed = disease_id, params, params["seed"]
        self.source = SIGNALS[disease_id]()
        self.reader = READERS[disease_id]
        self.raw = DATA / "raw" / f"{disease_id}.zip"
        self.model_dir = Path("models") / disease_id

    def run(self) -> None:
        fetch(*self.source.archive, self.raw)
        with zipfile.ZipFile(self.raw) as archive:
            stretches = list(self.source.stretches(archive, self.seed))
        # Every second stretch of a person says little that is new, and doubles the time to learn.
        learn = [s for s in stretches if s.side == "train"]
        train = self.measure(learn[::2] if len(learn) > 1000 else learn)
        test = self.measure([s for s in stretches if s.side == "test"])
        logger.info("Pieces ready", extra={"train": len(train.x), "test": len(test.x), "missed": train.missed + test.missed})

        folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=self.seed).split(train.x, train.ill, train.person))
        held_back = {}
        for name, model in candidates(self.seed).items():
            p = 1 - cross_val_predict(model, train.x, train.kind, cv=folds, method="predict_proba")[:, 0]
            held_back[name] = p
            logger.info("Tried %s", name, extra=self.summary(train.ill, p))
        chosen = min(held_back, key=lambda n: brier_score_loss(train.ill, held_back[n]))
        p = held_back[chosen]
        cut, share = self.pick_limits(train, p)
        logger.info("Selected %s", chosen, extra={"cut": round(cut, 4), "share": share})

        model = candidates(self.seed)[chosen].fit(train.x, train.kind)
        shares = model.predict_proba(test.x)
        self.package(model, chosen, cut, share, held_back, train, test, shares, stretches)

    def measure(self, stretches: list[Stretch]) -> Part:
        rows, kinds, people, names, missed = [], [], [], [], 0
        for s in stretches:
            pieces, x = self.reader.read(s.recording)
            kind, lost = self.source.judge(s, pieces, self.reader.rate)
            keep = kind != UNSURE
            missed += lost
            rows.append(x[keep])
            kinds.append(kind[keep])
            people += [s.person] * int(keep.sum())
            names += [s.name] * int(keep.sum())
        return Part(np.concatenate(rows), np.concatenate(kinds), np.array(people), np.array(names), missed)

    @staticmethod
    def summary(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
        return {"brier": round(float(brier_score_loss(y, p)), 4), "roc_auc": round(float(roc_auc_score(y, p)), 4)}

    @staticmethod
    def by_stretch(part: Part, flagged: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The true and the marked share of unusual pieces in every stretch."""
        _, at = np.unique(part.stretch, return_inverse=True)
        count = np.bincount(at)
        return np.bincount(at, part.ill) / count, np.bincount(at, flagged) / count

    def pick_limits(self, part: Part, p: np.ndarray) -> tuple[float, float]:
        """From which probability a piece is marked, and from which share of marks a recording is flagged.

        The best balance on training people, where single pieces and whole recordings count the same.
        """
        ill, best = part.ill == 1, (-1.0, 0.5, 0.02)
        for cut in np.unique(np.round(np.quantile(p, np.linspace(0.5, 0.995, 60)), 4)):
            flagged = p >= cut
            pieces = flagged[ill].mean() + (~flagged[~ill]).mean()
            true, marked = self.by_stretch(part, flagged)
            odd = true > self.TROUBLE
            for share in (0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3):
                whole = (marked[odd] >= share).mean() + (marked[~odd] < share).mean()
                best = max(best, (float(pieces + whole), float(cut), share))
        return best[1], best[2]

    TROUBLE = 0.01  # a recording counts as unusual when more than this share of its pieces are

    def package(
        self, model: Any, chosen: str, cut: float, share: float, held_back: dict[str, np.ndarray],
        train: Part, test: Part, shares: np.ndarray, stretches: list[Stretch],
    ) -> None:  # fmt: skip
        y, p = test.ill, 1 - shares[:, 0]
        flagged = p >= cut
        true, marked = self.by_stretch(test, flagged)
        ill = true > self.TROUBLE
        kinds = self.source.kinds
        blob = pickle.dumps(model)
        stats = [describe_trace(s.recording, len(self.reader.read(s.recording)[0])) for s in stretches if s.side == "train"][::4]
        everyone = len({s.person for s in stretches})
        manifest = {
            "disease_id": self.disease_id,
            "algorithm": chosen,
            "model_file": "model.pkl",
            "model_sha256": hashlib.sha256(blob).hexdigest(),
            "sklearn_version": sklearn.__version__,
            "threshold": share,
            "piece_threshold": round(cut, 4),
            "piece": self.reader.piece,
            "kinds": [{"key": k.key, "name": k.name, "flagged": k.flagged} for k in kinds],
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "features": list(stats[0]),
            "data": {
                "title": self.source.title,
                "url": self.source.url,
                "sha256": self.source.archive[1],
                "rows": len(train.x) + len(test.x),
                "people": everyone,
                "group": self.source.person,
                "positive_rate": round(float(np.r_[train.ill, test.ill].mean()), 4),
                "population": self.source.population,
                "caveats": list(self.source.caveats),
            },
            "evaluation": {
                "method": f"{len(set(test.person))} {self.source.person} held out of training and of every choice, scored once",
                **evaluate(y, p, flagged, cut, test.person, self.seed),
                **curves(y, p),
                "stretch_sensitivity": round(float((marked[ill] >= share).mean()), 4),
                "stretch_specificity": round(float((marked[~ill] < share).mean()), 4),
                "pieces_found": round(1 - test.missed / (test.missed + len(test.x)), 4),
                "stretches": {"unusual": int(ill.sum()), "usual": int((~ill).sum())},
                "by_kind": [
                    {"name": k.name, "flagged": k.flagged, "tested": int((test.kind == i).sum()),
                     "marked": round(float(flagged[test.kind == i].mean()), 4)}
                    for i, k in enumerate(kinds) if (test.kind == i).any()
                ],
                "tried": [{"algorithm": n, **self.summary(train.ill, q)} for n, q in held_back.items()],
            },
            "reference": {k: profile([s[k] for s in stats], bins=self.params["drift"]["bins"]) for k in stats[0]},
        }  # fmt: skip
        shutil.rmtree(self.model_dir, ignore_errors=True)
        (self.model_dir / "samples").mkdir(parents=True)
        (self.model_dir / "model.pkl").write_bytes(blob)
        self.write_samples([s for s in stretches if s.side == "test"], test)
        RunTracker(self.disease_id, self.model_dir).record(manifest, {"seed": self.seed, "stretch": STRETCH})

    def write_samples(self, stretches: list[Stretch], test: Part, seconds: float = 40) -> None:
        """One test recording for every kind: the first in which it is common. Chosen by the true labels, not by the result."""
        share = {}
        for s in stretches:
            kinds = test.kind[test.stretch == s.name]
            if len(kinds):
                share[s.name] = np.bincount(kinds, minlength=len(self.source.kinds)) / len(kinds)
        by_name = {s.name: s for s in stretches}
        for number, k in enumerate(reversed(range(len(self.source.kinds))), start=1):
            level = max(v[k] for v in share.values()) * 0.6
            name = next(n for n, v in share.items() if v[k] >= level)
            rec = by_name[name].recording
            values = rec.values[: int(seconds * rec.rate)]
            text = f"# {rec.rate:g} Hz\n" + "\n".join(f"{v:g}" for v in values) + "\n"
            (self.model_dir / "samples" / f"recording-{number}.csv").write_text(text, newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disease", choices=SIGNALS)
    args = parser.parse_args()
    SignalTrainer(args.disease, yaml.safe_load(Path("params.yaml").read_text())).run()


if __name__ == "__main__":
    run(main)
