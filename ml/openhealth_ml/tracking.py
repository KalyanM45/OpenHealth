"""Writes a model package (manifest, metrics) and records the run in MLflow."""

import hashlib
import json
import os
from pathlib import Path

from app.core.logging import get_logger

from openhealth_ml import REPO_ROOT

logger = get_logger("ml.tracking")


def version_of(manifest: dict) -> str:
    """Names everything that affects a result, so the same data, code and parameters give the same version."""
    parts = [manifest[k] for k in ("model_sha256", "threshold", "reference")] + [manifest.get("keep_threshold")]
    parts += [manifest[k] for k in ("serious_from", "min_track", "calibration", "piece_threshold") if k in manifest]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]


class RunTracker:
    """Writes the manifest and metrics of a trained model and records the run in MLflow."""

    def __init__(self, disease_id: str, model_dir: Path, metrics_dir: Path = Path("metrics"), use_mlflow: bool = True) -> None:
        self.disease_id = disease_id
        self.model_dir = model_dir
        self.metrics_dir = metrics_dir
        self.use_mlflow = use_mlflow

    def record(self, manifest: dict, params: dict) -> None:
        manifest["version"] = version_of(manifest)
        metrics = {k: v for k, v in manifest["evaluation"].items() if isinstance(v, int | float)}
        self._write(self.model_dir / "manifest.json", manifest)
        self._write(self.metrics_dir / f"{self.disease_id}.json", metrics)
        logger.info(
            "Model packaged",
            extra={"disease": self.disease_id, "version": manifest["version"], "algorithm": manifest["algorithm"], **metrics},
        )
        if self.use_mlflow:
            self._log_to_mlflow(manifest, metrics, params)

    @staticmethod
    def _write(path: Path, content: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, indent=2) + "\n", newline="\n")

    def _log_to_mlflow(self, manifest: dict, metrics: dict, params: dict) -> None:
        import mlflow

        mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{(REPO_ROOT / 'ml' / 'mlflow.db').as_posix()}"))
        mlflow.set_experiment(f"openhealth-{self.disease_id}")
        with mlflow.start_run(run_name=manifest["version"]):
            mlflow.log_params({"algorithm": manifest["algorithm"], **params})
            mlflow.log_metrics({**metrics, "threshold": manifest["threshold"]})
            mlflow.set_tags({"data_sha256": manifest["data"]["sha256"], "version": manifest["version"]})
            mlflow.log_artifacts(str(self.model_dir))
