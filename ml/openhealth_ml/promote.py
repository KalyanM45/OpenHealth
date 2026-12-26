"""Gate a trained model and, if it passes, make it the version the API serves.

Registry layout (`Artifacts/registry`):
    <disease>/<version>/{model.pkl or model.onnx, manifest.json, samples/}   immutable versions
    <disease>/champion.json                         {"version", "previous", "promoted_at"}
"""

import argparse
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

import yaml
from app.core.logging import get_logger

from openhealth_ml import REPO_ROOT
from openhealth_ml.cli import PipelineError, run
from openhealth_ml.datasets import DATASETS
from openhealth_ml.familiar import describe
from openhealth_ml.images import COLLECTIONS
from openhealth_ml.photos import ALBUMS
from openhealth_ml.signals import SIGNALS
from openhealth_ml.vision import STACKS

logger = get_logger("ml.promote")

MODELS = [*STACKS, *COLLECTIONS, *ALBUMS, *SIGNALS, *DATASETS]
REGISTRY = REPO_ROOT / "Artifacts" / "registry"


class QualityGates:
    """The limits in ``params.yaml`` that a model must meet before it is served."""

    def __init__(self, params: dict) -> None:
        self.params = params

    def check(self, evaluation: dict, champion: dict | None, disease_id: str | None = None) -> list[dict]:
        """`min_x` and `max_x` bound metric x. The primary metric may also not fall behind the served version."""
        located = "mean_iou" in evaluation
        gates = self.params["image_gates"].get(disease_id) or self.params["vision_gates" if located else "gates"]
        checks = []
        for gate, limit in gates.items():
            kind, metric = gate.split("_", 1)
            value = evaluation[metric]
            checks.append(
                {"name": gate, "value": value, "limit": limit, "passed": value >= limit if kind == "min" else value <= limit}
            )
        if champion:
            primary = "mean_iou" if located else "roc_auc"
            limit = round(champion["evaluation"][primary] - self.params["max_drop_vs_served"], 4)
            checks.append(
                {"name": f"{primary}_vs_served", "value": evaluation[primary], "limit": limit, "passed": evaluation[primary] >= limit}
            )
        return checks


class ReleaseManager:
    """Owns the registry folder: which versions exist and which one is served."""

    def __init__(self, registry: Path, gates: QualityGates) -> None:
        self.registry = registry
        self.gates = gates

    def pointer(self, disease_id: str) -> dict | None:
        path = self.registry / disease_id / "champion.json"
        return json.loads(path.read_text()) if path.exists() else None

    def promote(self, disease_id: str, model_dir: Path) -> bool:
        manifest = json.loads((model_dir / "manifest.json").read_text())
        version = manifest["version"]
        pointer = self.pointer(disease_id)
        champion = None
        if pointer and pointer["version"] != version:
            champion = json.loads((self.registry / disease_id / pointer["version"] / "manifest.json").read_text())

        manifest["gates"] = self.gates.check(manifest["evaluation"], champion, disease_id)
        failed = [g for g in manifest["gates"] if not g["passed"]]
        for g in failed:
            logger.warning("%s %s rejected: %s is %s, limit %s", disease_id, version, g["name"], g["value"], g["limit"])
        if failed:
            return False

        target = self.registry / disease_id / version
        if not target.exists():
            shutil.copytree(model_dir, target)
        # Same version means same model, but its notes and gates may have been updated since.
        (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        describe(disease_id, target)
        if pointer is None or pointer["version"] != version:
            self._point_to(disease_id, version, pointer["version"] if pointer else None)
        logger.info("%s %s is now serving", disease_id, version)
        return True

    def rollback(self, disease_id: str) -> None:
        pointer = self.pointer(disease_id)
        if not pointer or not pointer["previous"]:
            raise PipelineError(f"{disease_id} has no previous version to roll back to")
        self._point_to(disease_id, pointer["previous"], pointer["version"])
        logger.info("%s rolled back from %s to %s", disease_id, pointer["version"], pointer["previous"])

    def _point_to(self, disease_id: str, version: str, previous: str | None) -> None:
        path = self.registry / disease_id / "champion.json"
        pointer = {"version": version, "previous": previous, "promoted_at": datetime.now(UTC).isoformat(timespec="seconds")}
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(pointer, indent=2) + "\n")
        os.replace(temporary, path)  # atomic: the API never sees half a pointer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("diseases", nargs="*", metavar="disease", help="default: every disease")
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    args = parser.parse_args()
    diseases = args.diseases or MODELS
    if unknown := set(diseases) - set(MODELS):
        parser.error(f"unknown disease: {', '.join(sorted(unknown))}")
    releases = ReleaseManager(args.registry, QualityGates(yaml.safe_load(Path("params.yaml").read_text())))
    if args.rollback:
        if not args.diseases:
            parser.error("name the disease to roll back")
        for d in diseases:
            releases.rollback(d)
        return
    rejected = [d for d in diseases if not releases.promote(d, Path("models") / d)]
    if rejected:
        raise PipelineError(f"Not promoted: {', '.join(rejected)}")


if __name__ == "__main__":
    run(main)
