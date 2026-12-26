import asyncio
import hashlib
import io
import json
import pickle
import zipfile
from collections.abc import AsyncIterator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import sklearn
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sklearn.linear_model import LogisticRegression

from app.core.config import Settings
from app.detectors.catalog import DEFINITIONS
from app.main import create_app
from app.models.registry import LoadedModel, ModelRegistry
from app.monitoring import drift
from app.vision.tracking import Detection

HEART = next(d for d in DEFINITIONS if d.id == "heart-disease")
BRAIN = next(d for d in DEFINITIONS if d.id == "brain-tumor")
HEALTHY = {f.name: float(f.default) for f in HEART.features} | {"age": 30.0}


def _base_manifest(disease_id: str, version: str, trained_at: str) -> dict:
    return {
        "disease_id": disease_id,
        "algorithm": "test",
        "version": version,
        "trained_at": trained_at,
        "threshold": 0.5,
        "data": {"title": "Test", "url": "https://example.org", "people": 200, "population": "test people", "caveats": []},
        "evaluation": {"method": "Test", "sensitivity": 0.9, "specificity": 0.8, "ci95": {"sensitivity": [0.8, 1.0]}},
    }


def publish(root: Path, disease_id: str, manifest: dict, blob: bytes) -> None:
    folder = root / disease_id / manifest["version"]
    (folder / "samples").mkdir(parents=True)
    (folder / manifest["model_file"]).write_bytes(blob)
    manifest["model_sha256"] = hashlib.sha256(blob).hexdigest()
    (folder / "manifest.json").write_text(json.dumps(manifest))
    (root / disease_id / "champion.json").write_text(json.dumps({"version": manifest["version"], "previous": None}))


def publish_heart(root: Path, version: str = "heart-v1", trained_at: str = "2026-01-01T00:00:00+00:00") -> None:
    """A real scikit-learn model whose only signal is age: older than about 50 is flagged."""
    names = [f.name for f in HEART.features]
    rng = np.random.default_rng(0)
    frame = pd.DataFrame({n: rng.normal(HEALTHY[n], 0.01, 400) for n in names})
    frame["age"] = rng.uniform(20, 80, 400)
    model = LogisticRegression(max_iter=2000).fit(frame, frame["age"] > 50)
    manifest = _base_manifest("heart-disease", version, trained_at) | {
        "sklearn_version": sklearn.__version__,
        "features": names,
        "model_file": "model.pkl",
        "reference": {n: drift.profile(frame[n], bins=5) for n in names},
    }
    publish(root, "heart-disease", manifest, pickle.dumps(model))


class BrightSpotModel:
    """Stands in for the detector: boxes whatever is brighter than 200."""

    def detect(self, frame: int, image: np.ndarray, min_score: float) -> list[Detection]:
        ys, xs = np.where(image > 200)
        if not len(xs):
            return []
        h, w = image.shape
        return [Detection(frame, (xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h), 0.9)]


def slices(count: int = 12, spot: range = range(4, 9), size: int = 64) -> list[np.ndarray]:
    frames = []
    for i in range(count):
        image = with_corner(np.full((size, size), 40, np.uint8))
        if i in spot:
            image[16:32, 32:48] = 255
        frames.append(image)
    return frames


def with_corner(image: np.ndarray) -> np.ndarray:
    """A plain picture with something in it, since plain ones are refused."""
    image = image.copy()
    image[:8, :8] = 150
    return image


def png(image: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, format="PNG")
    return buffer.getvalue()


def zipped(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


@pytest.fixture
def registry_dir(tmp_path: Path) -> Path:
    root = tmp_path / "registry"
    publish_heart(root)
    manifest = _base_manifest("brain-tumor", "brain-v1", "2026-01-01T00:00:00+00:00") | {
        "keep_threshold": 0.2,
        "model_file": "model.onnx",
        "reference": {},
    }
    publish(root, "brain-tumor", manifest, b"stub")
    archive = zipped({f"{i}.png": png(s) for i, s in enumerate(slices())})
    (root / "brain-tumor" / "brain-v1" / "samples" / "patient-1.zip").write_bytes(archive)
    return root


def stub_brain(models: ModelRegistry) -> None:
    models._loaded["brain-tumor"] = LoadedModel("brain-tumor", "brain-v1", models.manifest("brain-tumor"), BrightSpotModel())


@pytest.fixture
def settings(tmp_path: Path, registry_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        registry_dir=registry_dir,
        data_dir=tmp_path / "data",
        log_dir=None,
        gemini_api_key=None,
        nvidia_api_key=None,
        ollama_url=None,
        web_search_key=None,
        queue_workers=2,
        queue_max_size=10,
        job_timeout_seconds=10,
        max_upload_mb=1,
    )


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        stub_brain(app.state.container.models)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            c.container = app.state.container
            yield c


async def wait_for_job(client: AsyncClient, job_id: str, max_wait: float = 5.0) -> dict:
    deadline = asyncio.get_running_loop().time() + max_wait
    while True:
        job = (await client.get(f"/api/v1/analyses/{job_id}")).json()
        if job["status"] in {"succeeded", "failed"}:
            return job
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError(f"job {job_id} did not finish: {job}")
        await asyncio.sleep(0.02)
