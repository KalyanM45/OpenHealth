"""Serves whichever model version `champion.json` points at, and notices when that changes.

Promotion and rollback only rewrite the pointer, so a new model goes live without restarting the API.
"""

import hashlib
import json
import pickle
import threading
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

import numpy as np
import sklearn

from app.core.exceptions import ModelUnavailableError
from app.core.logging import get_logger
from app.vision.familiar import Eye

logger = get_logger("models")


@dataclass(frozen=True)
class LoadedModel:
    disease_id: str
    version: str
    manifest: dict[str, Any]
    model: Any  # sklearn pipeline, YoloDetector or PhotoSorter


class ModelRegistry:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._loaded: dict[str, LoadedModel] = {}
        self._lock = threading.Lock()
        self._pictures: dict[tuple[str, str], dict[str, Any] | None] = {}

    def pointer(self, disease_id: str) -> dict[str, Any] | None:
        try:
            return json.loads((self.root / disease_id / "champion.json").read_text())
        except FileNotFoundError:
            return None

    def manifest(self, disease_id: str, version: str | None = None) -> dict[str, Any] | None:
        if version is None:
            pointer = self.pointer(disease_id)
            if pointer is None:
                return None
            version = pointer["version"]
        try:
            return json.loads((self.root / disease_id / version / "manifest.json").read_text())
        except FileNotFoundError:
            return None

    def versions(self, disease_id: str) -> list[dict[str, Any]]:
        manifests = [json.loads(p.read_text()) for p in (self.root / disease_id).glob("*/manifest.json")]
        return sorted(manifests, key=lambda m: m["trained_at"], reverse=True)

    def samples(self, disease_id: str) -> dict[str, Path]:
        pointer = self.pointer(disease_id)
        folder = self.root / disease_id / pointer["version"] / "samples" if pointer else None
        return {p.stem: p for p in sorted(folder.glob("*.*"))} if folder else {}

    def get(self, disease_id: str) -> LoadedModel:
        """Blocking: call from a worker thread."""
        pointer = self.pointer(disease_id)
        if pointer is None:
            raise ModelUnavailableError("No model has passed its quality gates for this condition yet")
        with self._lock:
            current = self._loaded.get(disease_id)
            if current is None or current.version != pointer["version"]:
                current = self._load(disease_id, pointer["version"])
                self._loaded[disease_id] = current
            return current

    def _load(self, disease_id: str, version: str) -> LoadedModel:
        manifest = self.manifest(disease_id, version)
        if manifest is None:
            raise ModelUnavailableError(f"Model version {version} is missing from the registry")
        path = self.root / disease_id / version / manifest["model_file"]
        try:
            blob = path.read_bytes()
        except FileNotFoundError:
            raise ModelUnavailableError(f"Model file {path.name} is missing from the registry") from None
        # Unpickling runs code, so only load the exact bytes the training pipeline recorded.
        if hashlib.sha256(blob).hexdigest() != manifest["model_sha256"]:
            logger.error("Checksum mismatch, refusing to load", extra={"disease": disease_id, "version": version})
            raise ModelUnavailableError("The model file does not match its manifest")
        if path.suffix == ".onnx":
            from app.vision.sorter import PhotoSorter
            from app.vision.yolo import YoloDetector

            model: Any = PhotoSorter(path) if "kinds" in manifest else YoloDetector(path)
        else:
            if manifest["sklearn_version"] != sklearn.__version__:
                logger.warning(
                    "%s was trained with scikit-learn %s, serving %s", disease_id, manifest["sklearn_version"], sklearn.__version__
                )
            model = pickle.loads(blob)  # noqa: S301 - checksum verified above
        logger.info("Loaded model", extra={"disease": disease_id, "version": version})
        return LoadedModel(disease_id, version, manifest, model)

    @staticmethod
    def _familiar(path: Path) -> dict[str, Any] | None:
        if not path.exists():
            return None
        with np.load(path, allow_pickle=False) as stored:
            return dict(stored)

    def familiar(self) -> dict[str, dict[str, Any]]:
        """Of every served model that reads pictures, where its training pictures lie."""
        known = {}
        for path in self.root.glob("*/champion.json"):
            disease_id = path.parent.name
            pointer = self.pointer(disease_id)
            if pointer is None:
                continue
            key = (disease_id, pointer["version"])
            if key not in self._pictures:
                self._pictures[key] = self._familiar(path.parent / pointer["version"] / "familiar.npz")
            if self._pictures[key] is not None:
                known[disease_id] = self._pictures[key]
        return known

    @cached_property
    def eye(self) -> Eye | None:
        """The general network that notices pictures of something else. Shared by all conditions."""
        path = self.root / "eye.onnx"
        if path.exists():
            return Eye(path)
        logger.warning("There is no eye.onnx in the registry, so unfamiliar pictures are not noticed")
        return None
