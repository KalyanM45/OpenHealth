"""Describe the training pictures of a model, so that the API can refuse pictures of something else.

    python -m openhealth_ml.familiar skin retina     add it to the served versions

`promote` does the same for every new version. The network that looks at the pictures is MobileNetV3-Small, trained on everyday photos.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from app.core.logging import get_logger
from app.vision.familiar import SIDE, Eye, away, learn

from openhealth_ml import REPO_ROOT
from openhealth_ml.cli import PipelineError, run

logger = get_logger("ml.familiar")

DATA = Path("data")
REGISTRY = REPO_ROOT / "Artifacts" / "registry"
PICTURES = 900
#: Of the pictures kept back for it, one in a hundred may lie beyond the limit, times this much room.
WITHIN, ROOM = 0.99, 1.0
SEED = 20261226


def eye(path: Path) -> Eye:
    if not path.exists():
        import torch
        import torchvision

        class Features(torch.nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.features = torchvision.models.mobilenet_v3_small(weights="IMAGENET1K_V1").features
                self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
                self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

            def forward(self, picture: "torch.Tensor") -> "torch.Tensor":
                return self.features((picture - self.mean) / self.std).mean((2, 3))

        path.parent.mkdir(parents=True, exist_ok=True)
        torch.onnx.export(
            Features().eval(), torch.zeros(1, 3, SIDE, SIDE), str(path),
            input_names=["picture"], output_names=["seen"], opset_version=17, dynamo=False,
        )  # fmt: skip
    return Eye(path)


def training_pictures(disease_id: str) -> list[np.ndarray]:
    """Some prepared pictures that the model was trained on, or none when it does not read pictures."""
    rng = np.random.default_rng(SEED)
    table = DATA / "photos" / disease_id / "table.csv"
    if table.exists():
        import pandas as pd

        rows = np.flatnonzero((pd.read_csv(table, usecols=["side"]).side == "train").to_numpy())
        store = np.load(min(table.parent.glob("*.npy"), key=lambda p: int(p.stem)), mmap_mode="r")
        pictures = [np.array(store[i]) for i in np.sort(rng.permutation(rows)[:PICTURES])]
        return [p[..., 0] if p.shape[-1] == 1 else p for p in pictures]
    for folder in (DATA / "images" / disease_id, DATA / "stacks" / disease_id):
        files = sorted((folder / "images" / "train").glob("*.*"))
        if files:
            chosen = [files[i] for i in np.sort(rng.permutation(len(files))[:PICTURES])]
            return [cv2.cvtColor(cv2.imread(str(f)), cv2.COLOR_BGR2RGB) for f in chosen]
    return []


def vary(picture: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The same thing framed and lit a little differently, as other people would photograph it."""
    h, w = picture.shape[:2]
    top, bottom, left, right = rng.uniform(0, 0.15, 4)
    part = picture[int(h * top) : int(h * (1 - bottom)), int(w * left) : int(w * (1 - right))].astype(np.float32)
    return np.clip(part * rng.uniform(0.75, 1.25) + rng.uniform(-15, 15), 0, 255).astype(np.uint8)


def describe(disease_id: str, version: Path) -> bool:
    """Writes `familiar.npz` into the folder of a model version."""
    pictures = training_pictures(disease_id)
    if not pictures:
        return False
    rng = np.random.default_rng(SEED)
    look = eye(version.parent.parent / "eye.onnx")
    order = rng.permutation(len(pictures))
    kept = max(20, len(pictures) // 5)
    both = [np.concatenate([look.see([pictures[i] for i in part]), look.see([vary(pictures[i], rng) for i in part])])
            for part in (order[kept:], order[:kept])]  # fmt: skip
    known = learn(both[0])
    limit = float(np.quantile(away(both[1], known), WITHIN)) * ROOM
    np.savez_compressed(version / "familiar.npz", limit=limit, **known)
    logger.info("Training pictures described", extra={"disease": disease_id, "pictures": len(pictures)})
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("diseases", nargs="+", metavar="disease")
    for disease_id in parser.parse_args().diseases:
        folder = REGISTRY / disease_id
        if not describe(disease_id, folder / json.loads((folder / "champion.json").read_text())["version"]):
            raise PipelineError(f"No prepared pictures of {disease_id} were found")


if __name__ == "__main__":
    run(main)
