"""Trains, compares and packages a model that sorts pictures into kinds.

    python -m openhealth_ml.photo_train skin

1. Every approach is tried with every network, in short runs on part of the training pictures.
2. The best network of each approach is tuned, with the same settings tried for all.
3. The best of each approach is trained in full, next to a plain network with standard settings.
4. People held back for choosing pick the winner and set its cut-off. Only then are all of them scored on the test people.
"""

import argparse
import hashlib
import json
import shutil
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import torchvision
import yaml
from app.core.logging import get_logger
from app.monitoring.drift import profile as drift_profile
from app.vision.sorter import PhotoSorter, probabilities
from scipy.optimize import minimize
from sklearn.metrics import confusion_matrix, roc_auc_score
from torch import nn
from torch.nn import functional as F

from openhealth_ml.cli import run
from openhealth_ml.measures import DECIDER, best_by_measure, measure
from openhealth_ml.photo_playbook import GIVEAWAY, NETWORKS, USUAL, Plan, Recipe, draws, look_at, plan
from openhealth_ml.photos import ALBUMS, DATA, SIZES
from openhealth_ml.tracking import RunTracker
from openhealth_ml.train import compare, curves, evaluate, pick_threshold

logger = get_logger("ml.photo_train")

GPU = "cuda" if torch.cuda.is_available() else "cpu"
TRIAL_PICTURES, TRIAL_EPOCHS = 1500, 4
FULL_VIEWS, FULL_EPOCHS = 50_000, (5, 12)  # pictures shown in a full training, and the limits on rounds
BATCH = 32
# The channels-last memory layout is left out on purpose: it made a step 5 to 8 times slower on an RTX 3050.


class Network(nn.Module):
    """A ready-made network with one map per kind on top. A kind's score is the average of its map."""

    def __init__(self, recipe: Recipe, kinds: int, pretrained: bool = True) -> None:
        super().__init__()
        whole = getattr(torchvision.models, recipe.network)(weights="DEFAULT" if pretrained else None)
        if recipe.network.startswith("resnet"):
            self.body, width = nn.Sequential(*list(whole.children())[:-2]), whole.fc.in_features
        else:
            self.body, width = whole.features, whole.classifier[-1].in_features
        self.norm = nn.BatchNorm2d(width)
        self.top = nn.Conv2d(width, kinds, 1)
        self.even_light = recipe.even_light
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if self.even_light:
            middle = x.mean((1, 2, 3), keepdim=True)
            x = (x - middle) / (((x - middle) ** 2).mean((1, 2, 3), keepdim=True).sqrt() + 0.05)
        else:
            x = (x - self.mean) / self.std
        return self.top(F.dropout2d(self.norm(self.body(x)), 0.2, self.training))


def vary(x: torch.Tensor, how: str, turns: str) -> torch.Tensor:
    """Small changes a new picture could also have, made on the graphics card."""
    if how == "none":
        return x
    n, strong = len(x), how == "strong"

    def draw(reach: float) -> torch.Tensor:
        return (torch.rand(n, device=x.device) * 2 - 1) * reach

    angle = draw(np.pi if turns == "any" else np.pi / 18 if strong else np.pi / 36)
    zoom = 1 + draw(0.25 if strong else 0.1)
    flip = torch.where(torch.rand(n, device=x.device) < 0.5, -1.0, 1.0) if turns != "none" else torch.ones(n, device=x.device)
    shift = 0.1 if strong else 0.05
    rows = [torch.stack([zoom * flip * angle.cos(), -zoom * angle.sin(), draw(shift)], 1),
            torch.stack([zoom * flip * angle.sin(), zoom * angle.cos(), draw(shift)], 1)]  # fmt: skip
    grid = F.affine_grid(torch.stack(rows, 1), x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="reflection", align_corners=False)
    reach = 0.25 if strong else 0.1
    middle = x.mean((1, 2, 3), keepdim=True)
    x = (x - middle) * (1 + draw(reach).view(-1, 1, 1, 1)) + middle * (1 + draw(reach).view(-1, 1, 1, 1))
    if strong:
        x = x * (1 + (torch.rand(n, 3, 1, 1, device=x.device) * 2 - 1) * 0.08)
    return x.clamp(0, 1)


class Pictures:
    """The prepared pictures of one condition."""

    def __init__(self, disease_id: str) -> None:
        self.album = ALBUMS[disease_id]
        folder = DATA / "photos" / disease_id
        self.table = pd.read_csv(folder / "table.csv", dtype={"person": str, "name": str})
        self.stores = {s: np.load(folder / f"{s}.npy", mmap_mode="r") for s in SIZES if (folder / f"{s}.npy").exists()}
        self.keys = [k.key for k in self.album.kinds]
        self.kind = self.table["kind"].map(self.keys.index).to_numpy()
        self.flagged = np.array([k.flagged for k in self.album.kinds])
        self.ill = self.flagged[self.kind].astype(int)

    def side(self, name: str) -> np.ndarray:
        return np.flatnonzero(self.table["side"] == name)

    def batch(self, rows: np.ndarray, size: int) -> torch.Tensor:
        at = self.table["at"].to_numpy()[rows]
        order = np.argsort(at)
        pixels = np.empty((len(rows), *self.stores[size].shape[1:]), np.uint8)
        pixels[order] = self.stores[size][at[order]]
        x = torch.from_numpy(pixels).to(GPU, non_blocking=True).permute(0, 3, 1, 2).float() / 255
        return x.expand(-1, 3, -1, -1)


def micro_batch(recipe: Recipe) -> int:
    """How many pictures fit on a 4 GB card at once."""
    room = {"resnet18": 32, "efficientnet_b0": 32, "convnext_tiny": 16}[recipe.network]
    return max(4, min(BATCH, int(room * (224 / recipe.size) ** 2) // 4 * 4))


def fit(pictures: Pictures, recipe: Recipe, rows: np.ndarray, epochs: int, seed: int) -> Network:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    kinds = pictures.kind[rows]
    counts = np.bincount(kinds, minlength=len(pictures.keys)).clip(1)
    rarity = len(rows) / (len(counts) * counts)
    weight = torch.tensor(rarity, dtype=torch.float32, device=GPU) if recipe.approach == "weights" else None

    model = Network(recipe, len(pictures.keys)).to(GPU)
    rates = [{"params": model.body.parameters(), "lr": recipe.learning_rate},
             {"params": [*model.norm.parameters(), *model.top.parameters()], "lr": recipe.learning_rate * 5}]  # fmt: skip
    optimiser = torch.optim.AdamW(rates, weight_decay=recipe.weight_decay)
    steps = max(1, len(rows) // BATCH) * epochs
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, [r["lr"] for r in rates], steps, pct_start=0.2)
    scaler = torch.amp.GradScaler(GPU)
    micro = micro_batch(recipe)
    model.train()
    for _ in range(epochs):
        if recipe.approach == "copies":
            order = rng.choice(rows, len(rows), p=rarity[kinds] / rarity[kinds].sum())
        else:
            order = rng.permutation(rows)
        for start in range(0, len(order) - BATCH + 1, BATCH):
            chosen = order[start : start + BATCH]
            for i in range(0, BATCH, micro):
                part = chosen[i : i + micro]
                target = torch.from_numpy(pictures.kind[part]).to(GPU)
                x = vary(pictures.batch(part, recipe.size), recipe.variation, pictures.album.turns)
                with torch.autocast(GPU, torch.float16, enabled=GPU == "cuda"):
                    scores = model(x).mean((2, 3))
                loss = F.cross_entropy(scores.float(), target, weight, reduction="none", label_smoothing=recipe.smoothing)
                if recipe.approach == "focus":
                    loss = loss * (1 - scores.float().softmax(1).gather(1, target[:, None])[:, 0]) ** 2
                scaler.scale(loss.sum() / BATCH).backward()
            scaler.unscale_(optimiser)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimiser)
            scaler.update()
            optimiser.zero_grad(set_to_none=True)
            schedule.step()
    return model.eval()


@torch.inference_mode()
def scores_of(pictures: Pictures, model: Network, rows: np.ndarray, size: int) -> np.ndarray:
    found = []
    for i in range(0, len(rows), 64):
        with torch.autocast(GPU, torch.float16, enabled=GPU == "cuda"):
            found.append(model(pictures.batch(rows[i : i + 64], size)).mean((2, 3)).float().cpu().numpy())
    return np.concatenate(found)


def calibrate(scores: np.ndarray, kind: np.ndarray) -> dict[str, Any]:
    """One scale and one shift per kind, so probabilities match how often each kind really occurs in the held-back people."""

    def loss(v: np.ndarray) -> float:
        p = probabilities(scores, {"scale": np.exp(v[0]), "shift": v[1:]})
        return float(-np.log(p[np.arange(len(kind)), kind].clip(1e-9)).mean() + 1e-3 * (v**2).sum())

    v = minimize(loss, np.zeros(scores.shape[1] + 1), method="L-BFGS-B").x
    return {"scale": round(float(np.exp(v[0])), 5), "shift": [round(float(s), 5) for s in v[1:]]}


class PhotoTrainer:
    def __init__(self, disease_id: str, params: dict) -> None:
        self.disease_id, self.params, self.seed = disease_id, params, params["seed"]
        self.pictures = Pictures(disease_id)
        self.train, self.val, self.test = (self.pictures.side(s) for s in ("train", "val", "test"))
        self.model_dir = Path("models") / disease_id
        self.work = DATA / "runs" / disease_id  # finished runs are kept here, so an interrupted search can go on

    # ------------------------------------------------------------------ one run

    def judge(
        self, scores: np.ndarray, rows: np.ndarray, calibration: dict[str, Any], cut: float | None
    ) -> tuple[dict, np.ndarray, float]:
        p = probabilities(scores, calibration)[:, self.pictures.flagged].sum(1)
        y = self.pictures.ill[rows]
        cut = pick_threshold(y, p, self.params["target_sensitivity"]) if cut is None else cut
        return measure(y, p, p >= cut, cut), p, cut

    def attempt(self, recipe: Recipe, full: bool) -> dict[str, Any]:
        """Trains one recipe and scores it on the held-back people. The test people are not touched here."""
        name = hashlib.sha256(json.dumps([asdict(recipe), full, self.seed, len(self.train)]).encode()).hexdigest()[:12]
        path = self.work / f"{name}.json"
        if path.exists():
            return json.loads(path.read_text())
        started = time.perf_counter()
        if full:
            rows, epochs = self.train, int(np.clip(round(FULL_VIEWS / len(self.train)), *FULL_EPOCHS))
        else:
            rng = np.random.default_rng(self.seed)
            rows = rng.choice(self.train, min(TRIAL_PICTURES, len(self.train)), replace=False)
            epochs = TRIAL_EPOCHS
        model = fit(self.pictures, recipe, rows, epochs, self.seed)
        val = self.val if full or len(self.val) <= 2000 else np.random.default_rng(0).choice(self.val, 2000, replace=False)
        scores = scores_of(self.pictures, model, val, recipe.size)
        calibration = calibrate(scores, self.pictures.kind[val])
        found, _, cut = self.judge(scores, val, calibration, None)
        row = {"id": name, "recipe": asdict(recipe), "full": full, "epochs": epochs, "pictures": len(rows), "cut": cut,
               "calibration": calibration, "held_back": found}  # fmt: skip
        self.work.mkdir(parents=True, exist_ok=True)
        if full:
            self.export(model, recipe, self.work / f"{name}.onnx")
        path.write_text(json.dumps(row))
        shown = {k: found[k] for k in ("brier", "roc_auc", "specificity")}
        about = {k: getattr(recipe, k) for k in ("approach", "network", "size")}
        logger.info("Full run" if full else "Trial", extra={**about,
                    **shown, "seconds": round(time.perf_counter() - started)})  # fmt: skip
        del model
        torch.cuda.empty_cache()
        return row

    def export(self, model: Network, recipe: Recipe, path: Path) -> None:
        model = model.float().cpu()
        torch.onnx.export(model, torch.zeros(1, 3, recipe.size, recipe.size), str(path), opset_version=17,
                          input_names=["picture"], output_names=["maps"], dynamo=False)  # fmt: skip

    # ------------------------------------------------------------------ the search

    def search(self, todo: Plan) -> tuple[list[dict], dict[str, dict]]:
        """Returns every trial, and one full run per approach plus the plain baseline."""

        def best(rows: list[dict]) -> dict:
            return min(rows, key=lambda r: r["held_back"][DECIDER])

        trials, finals = [], {"standard": self.attempt(todo.base, full=True)}
        for approach in todo.approaches:
            networks = [self.attempt(todo.base.but(approach=approach, network=n), full=False) for n in NETWORKS]
            start = Recipe(**best(networks)["recipe"])
            tuned = [self.attempt(start.but(**d), full=False) for d in draws(todo, self.seed)]
            trials += [*networks, *tuned]
            finals[approach] = self.attempt(Recipe(**best([*networks, *tuned])["recipe"]), full=True)
        return trials, finals

    def on_test(self, row: dict) -> dict[str, Any]:
        """Scores through the exact code that serves the model."""
        path = self.work / f"{row['id']}.onnx"
        sorter = PhotoSorter(path, threads=4)
        store, at = self.pictures.stores[row["recipe"]["size"]], self.pictures.table["at"].to_numpy()[self.test]
        scores = np.stack([sorter.maps(np.squeeze(store[i])).mean((1, 2)) for i in at])
        found, p, _ = self.judge(scores, self.test, row["calibration"], row["cut"])
        return {"measures": found, "p": p, "kinds": probabilities(scores, row["calibration"]), "path": path}

    # ------------------------------------------------------------------ the result

    def package(self) -> None:
        pictures, album = self.pictures, self.pictures.album
        table = pictures.table
        seen = look_at(table.iloc[self.train], list(pictures.stores), {k.key for k in album.kinds if k.flagged})
        search = self.params["photo_search"]
        todo = plan(seen, **search.get(self.disease_id, search["default"]))
        for t in todo.topics:
            logger.info("Topic: %s", t["topic"], extra={"applies": t["applies"]})
        trials, finals = self.search(todo)

        winner = min(finals, key=lambda k: finals[k]["held_back"][DECIDER])  # held-back people decide, never the test
        chosen = finals[winner]
        tested = {k: self.on_test(r) for k, r in finals.items()}
        y, people = pictures.ill[self.test], table["person"].to_numpy()[self.test]
        p, kinds = tested[winner]["p"], tested[winner]["kinds"]
        flagged = p >= chosen["cut"]
        truth = pictures.kind[self.test]
        guess = kinds.argmax(1)
        each = [k for k in range(len(pictures.keys)) if (truth == k).any()]
        flag_of = {k.key: k.flagged for k in album.kinds}

        self.model_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy(tested[winner]["path"], self.model_dir / "model.onnx")
        reference = {c: drift_profile(table.iloc[self.train][c], bins=self.params["drift"]["bins"])
                     for c in ("brightness", "contrast", "filled")}  # fmt: skip
        caveats = [*album.caveats]
        if seen.giveaway >= GIVEAWAY:
            caveats.append(f"File size and brightness alone tell ill from healthy with ROC AUC {seen.giveaway:.2f} in this data. "
                           "Part of the score may come from how the pictures were made, not from the illness.")  # fmt: skip
        manifest = {
            "disease_id": self.disease_id,
            "algorithm": chosen["recipe"]["network"],
            "way": winner,
            "choice": chosen["recipe"],
            "model_file": "model.onnx",
            "model_sha256": hashlib.sha256((self.model_dir / "model.onnx").read_bytes()).hexdigest(),
            "threshold": round(chosen["cut"], 4),
            "calibration": chosen["calibration"],
            "kinds": [asdict(k) for k in album.kinds],
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "features": list(reference),
            "data": {
                "title": album.title,
                "url": album.url,
                "sha256": album.archive[1],
                "rows": len(table),
                "people": int(table["person"].nunique()),
                "group": album.person,
                "positive_rate": round(float(pictures.ill.mean()), 4),
                "population": album.population,
                "caveats": caveats,
            },
            "evaluation": {
                "method": f"{len(self.test):,} pictures of {len(np.unique(people)):,} {album.person} held out of training, "
                "choosing and setting the cut-off",
                **evaluate(y, p, flagged, chosen["cut"], people, self.seed),
                **curves(y, p),
                "kind_auc": round(float(np.mean([roc_auc_score(truth == k, kinds[:, k]) for k in each])), 4),
                "kind_right": round(float((guess == truth).mean()), 4),
                "tested": {k: int((truth == i).sum()) for i, k in enumerate(pictures.keys)},
                "kind_flagged": {k: round(float(flagged[truth == i].mean()), 4) for i, k in enumerate(pictures.keys) if i in each},
                "kind_confusion": confusion_matrix(truth, guess, labels=range(len(pictures.keys))).tolist(),
                "flag_of": flag_of,
                "profile": asdict(seen),
                "topics": todo.topics,
                "trials": trials,
                "finals": {
                    k: {
                        "recipe": finals[k]["recipe"],
                        "epochs": finals[k]["epochs"],
                        "held_back": finals[k]["held_back"],
                        "test": t["measures"],
                        "against_usual": None if k == USUAL else compare(y, t["p"], tested[USUAL]["p"], people, self.seed),
                    }
                    for k, t in tested.items()
                },
                "best_by_measure": best_by_measure({k: t["measures"] for k, t in tested.items()}),
            },
            "reference": reference,
        }
        self.write_samples()
        RunTracker(self.disease_id, self.model_dir).record(manifest, chosen["recipe"])
        self.log_every_run(trials, finals, tested)

    def write_samples(self) -> None:
        """The first test pictures in file order, not the ones that score well."""
        out = self.model_dir / "samples"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        test = self.pictures.table.iloc[self.test]
        with self.pictures.album(self.disease_id).open() as archive:
            for number, kind in enumerate([self.pictures.keys[-1], self.pictures.keys[0]], start=1):
                member = test.loc[test["kind"] == kind, "member"].iloc[0]
                (out / f"image-{number}{Path(member).suffix}").write_bytes(archive.read(member))

    def log_every_run(self, trials: list[dict], finals: dict[str, dict], tested: dict[str, dict]) -> None:
        """All settings and all measures of all runs go to MLflow, not just the winner's."""
        import mlflow

        mlflow.set_experiment(f"openhealth-{self.disease_id}-search")
        for name, row in [*((f"trial {t['id']}", t) for t in trials), *finals.items()]:
            with mlflow.start_run(run_name=name):
                mlflow.log_params({**row["recipe"], "epochs": row["epochs"], "pictures": row["pictures"], "full": row["full"]})
                mlflow.log_metrics({f"held_back_{k}": v for k, v in row["held_back"].items() if isinstance(v, int | float)})
                if row["full"]:
                    mlflow.log_metrics({f"test_{k}": v for k, v in tested[name]["measures"].items() if isinstance(v, int | float)})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disease", choices=ALBUMS)
    args = parser.parse_args()
    PhotoTrainer(args.disease, yaml.safe_load(Path("params.yaml").read_text())).package()


if __name__ == "__main__":
    run(main)
