import json

import numpy as np
import pytest

from app.core.exceptions import InvalidInputError, ModelUnavailableError
from app.detectors.catalog import DEFINITIONS, PLANNED
from app.detectors.registry import DetectorRegistry
from app.domain.schemas import Modality
from app.models.registry import ModelRegistry
from app.monitoring import drift
from app.vision.frames import FrameStack
from tests.conftest import HEALTHY, publish_heart, slices, stub_brain


def test_catalog_is_well_formed() -> None:
    ids = [d.id for d in DEFINITIONS] + [p.id for p in PLANNED]
    assert len(ids) == len(set(ids))
    for spec in DEFINITIONS:
        assert [c.is_normal for c in spec.classes].count(True) == 1, spec.id
        assert bool(spec.features) == (spec.modality is Modality.TABULAR), spec.id
        for f in spec.features:
            assert f.min is None or f.max is None or f.min <= f.default <= f.max, (spec.id, f.name)


async def test_prediction_and_explanation(registry_dir) -> None:
    detector = DetectorRegistry(ModelRegistry(registry_dir)).get("heart-disease")
    young = (await detector.predict(HEALTHY)).prediction
    old = (await detector.predict(HEALTHY | {"age": 75.0})).prediction
    assert young.label.is_normal and not old.label.is_normal
    assert old.contributions[0].name == "age" and old.contributions[0].effect > 0
    assert young.contributions[0].effect < 0


def test_validation_reports_every_problem(registry_dir) -> None:
    detector = DetectorRegistry(ModelRegistry(registry_dir)).get("heart-disease")
    values = HEALTHY | {"sex": 7.0, "bogus": 1.0, "chol": float("nan")}
    del values["age"]
    with pytest.raises(InvalidInputError) as info:
        detector.validate(values)
    assert {e["field"] for e in info.value.details["errors"]} == {"age", "sex", "bogus", "chol"}


async def test_scan_finding_is_located_and_followed(registry_dir) -> None:
    models = ModelRegistry(registry_dir)
    stub_brain(models)
    detector = DetectorRegistry(models).get("brain-tumor")
    prediction = (await detector.predict(FrameStack(slices(), 1))).prediction
    [found] = prediction.tracks
    assert (found.first, found.last, len(found.boxes)) == (4, 8, 5)
    assert found.boxes[0].box == (0.5, 0.25, 0.75, 0.5)
    clear = (await detector.predict(FrameStack(slices(spot=range(0)), 1))).prediction
    assert clear.label.is_normal and clear.tracks == []


def test_new_champion_is_picked_up_without_a_restart(registry_dir) -> None:
    models = ModelRegistry(registry_dir)
    assert models.get("heart-disease").version == "heart-v1"
    publish_heart(registry_dir, "heart-v2", "2026-02-01T00:00:00+00:00")
    assert models.get("heart-disease").version == "heart-v2"
    assert [m["version"] for m in models.versions("heart-disease")] == ["heart-v2", "heart-v1"]


def test_a_changed_model_file_is_never_unpickled(registry_dir) -> None:
    (registry_dir / "heart-disease" / "heart-v1" / "model.pkl").write_bytes(b"tampered")
    with pytest.raises(ModelUnavailableError, match="does not match"):
        ModelRegistry(registry_dir).get("heart-disease")


def test_missing_model_is_unavailable(registry_dir) -> None:
    models = ModelRegistry(registry_dir)
    with pytest.raises(ModelUnavailableError):
        models.get("diabetes")
    assert DetectorRegistry(models).summary("diabetes").model is None


def test_drift_separates_same_and_shifted_data() -> None:
    rng = np.random.default_rng(1)
    reference = json.loads(json.dumps(drift.profile(rng.normal(0, 1, 2000), bins=5)))
    assert drift.status(drift.psi(rng.normal(0, 1, 1000), reference)) == "stable"
    assert drift.status(drift.psi(rng.normal(1.5, 1, 1000), reference)) == "shifted"


def test_drift_for_categories_uses_the_most_common_as_typical() -> None:
    reference = drift.profile([0, 0, 0, 3], bins=5, categories=[0, 1, 2, 3])
    assert reference["typical"] == 0
    assert drift.psi([0, 0, 0, 3], reference) == pytest.approx(0)
    assert drift.psi([2, 2, 2, 2], reference) > 0.25
