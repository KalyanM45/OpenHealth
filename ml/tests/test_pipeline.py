import json

import numpy as np
import pandas as pd
import pytest
import yaml
from app.vision.frames import FrameStack
from app.vision.tracking import Detection

from openhealth_ml import REPO_ROOT, cli
from openhealth_ml.datasets import DATASETS, feature_names, problems
from openhealth_ml.promote import QualityGates, ReleaseManager
from openhealth_ml.tracking import version_of
from openhealth_ml.train import folds, pick_threshold, sex_gap
from openhealth_ml.vision import boxes_from_mask, score, split_patients, summarise

PARAMS = yaml.safe_load((REPO_ROOT / "ml" / "params.yaml").read_text())
GOOD = {"roc_auc": 0.9, "sensitivity": 0.9, "specificity": 0.7, "brier_skill": 0.4}


def test_heart_labels_follow_the_original_source(tmp_path) -> None:
    """num = 0 means healthy. The popular Kaggle copy has this the wrong way round."""
    rows = ["63,1,1,145,233,1,2,150,0,2.3,3,0,6,0", "67,1,4,160,286,0,2,108,1,1.5,2,?,3,2"]
    (tmp_path / "heart.data").write_text("\n".join(rows))
    df = DATASETS["heart-disease"].parse(tmp_path / "heart.data")
    assert df["target"].tolist() == [0, 1]
    assert df["cp"].tolist() == [0, 3] and df["thal"].tolist() == [1, 2]
    assert np.isnan(df["ca"][1])


def test_a_dataset_that_breaks_the_contract_is_caught() -> None:
    names = feature_names("heart-disease")
    bad = pd.DataFrame([dict.fromkeys(names, 1.0) | {"age": 900.0, "target": 1}] * 5)
    assert any("age" in p for p in problems(bad, "heart-disease"))


def test_a_person_never_sits_in_both_train_and_test() -> None:
    groups = pd.Series(np.repeat(np.arange(20), 6))
    y = pd.Series(np.repeat(np.arange(20) % 2, 6))
    for fit, test in folds(5, groups, 42).split(y, y, groups):
        assert not set(groups[fit]) & set(groups[test])


def test_threshold_keeps_the_target_sensitivity() -> None:
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 500)
    p = np.clip(y * 0.3 + rng.uniform(0, 0.7, 500), 0, 1)
    t = pick_threshold(y, p, 0.9)
    assert (p[y == 1] >= t).mean() >= 0.9
    assert (p[y == 1] >= t + 0.02).mean() < 0.9  # and is not lower than it needs to be


def test_a_gap_between_the_sexes_is_disclosed() -> None:
    rows = [{"name": "Female", "sensitivity": 0.8}, {"name": "Male", "sensitivity": 0.91}]
    assert sex_gap(rows) == ["In testing it caught 80% of women and 91% of men who had the condition."]
    assert sex_gap([rows[0], {"name": "Male", "sensitivity": 0.82}]) == []


def test_patients_are_split_once_without_overlap() -> None:
    patients = [f"p{i}" for i in range(110)]
    split = split_patients(patients, 42, PARAMS["vision"])
    assert sorted(p for group in split.values() for p in group) == sorted(patients)
    assert (len(split["test"]), len(split["val"])) == (25, 15)
    assert split == split_patients(patients[::-1], 42, PARAMS["vision"])


def test_boxes_come_from_mask_regions_and_ignore_specks() -> None:
    mask = np.zeros((100, 100), np.uint8)
    mask[10:30, 20:40] = 255
    mask[80, 80] = 255
    assert boxes_from_mask(mask, 20) == [(0.2, 0.1, 0.4, 0.3)]


def test_scan_scoring_counts_finds_misses_and_false_alarms() -> None:
    box, elsewhere = (0.1, 0.1, 0.3, 0.3), (0.7, 0.7, 0.9, 0.9)
    stack = FrameStack([np.zeros((64, 64), np.uint8)] * 4, 1)
    stacks = {"found": (stack, [[box], [box], [], []]), "missed": (stack, [[box], [box], [], []])}
    detections = {
        "found": [[Detection(i, box, 0.9)] if i < 2 else [Detection(i, elsewhere, 0.9)] for i in range(4)],
        "missed": [[], [], [], []],
    }
    summary = summarise(score(stacks, detections, 0.5, 0.2))
    assert summary["patients_found"] == 0.5 and summary["sensitivity"] == 0.5
    assert summary["specificity"] == 0.5 and summary["false_tracks_per_scan"] == 0.5
    assert summary["mean_iou"] == pytest.approx(1)


def test_version_changes_with_the_cut_off_not_the_clock() -> None:
    manifest = {"model_sha256": "a", "threshold": 0.2, "reference": {}, "trained_at": "monday"}
    assert version_of(manifest) == version_of(manifest | {"trained_at": "tuesday"})
    assert version_of(manifest) != version_of(manifest | {"threshold": 0.3})


def test_gates_block_weak_models_and_regressions() -> None:
    def failed(evaluation, champion=None):
        return [c["name"] for c in QualityGates(PARAMS).check(evaluation, champion) if not c["passed"]]

    assert failed(GOOD) == []
    assert failed(GOOD | {"sensitivity": 0.5}) == ["min_sensitivity"]
    assert failed(GOOD | {"roc_auc": 0.85}, {"evaluation": GOOD}) == ["roc_auc_vs_served"]


def test_promote_then_roll_back(tmp_path) -> None:
    releases = ReleaseManager(tmp_path / "registry", QualityGates(PARAMS))

    def package(version: str, **metrics: float):
        folder = tmp_path / version
        folder.mkdir()
        (folder / "manifest.json").write_text(json.dumps({"version": version, "evaluation": GOOD | metrics}))
        return folder

    assert releases.promote("x", package("v1"))
    assert not releases.promote("x", package("bad", roc_auc=0.6))
    assert releases.pointer("x")["version"] == "v1"
    assert releases.promote("x", package("v2"))
    releases.rollback("x")
    assert releases.pointer("x")["version"] == "v1"


def test_a_failed_step_logs_why_and_exits_with_an_error(tmp_path, monkeypatch, capfd) -> None:
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path)

    def step() -> None:
        raise cli.PipelineError("the download changed")

    with pytest.raises(SystemExit) as stopped:
        cli.run(step)
    assert stopped.value.code == 1
    assert "the download changed" in capfd.readouterr().err
    assert "the download changed" in (tmp_path / "ml" / "logs" / "openhealth.log").read_text()
