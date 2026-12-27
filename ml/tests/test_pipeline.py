import json
import os
import pickle
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
import torch
import yaml
from app.detectors.derived import DERIVED, DerivedFeatures
from app.detectors.preparation import Balanced, DropRepeats, PullInExtremes, ShortenTails
from app.vision.frames import FrameStack
from app.vision.tracking import Detection
from PIL import Image
from sklearn.linear_model import LogisticRegression

from openhealth_ml import REPO_ROOT, cli
from openhealth_ml.datasets import DATASETS, GROUP, TARGET, feature_names, problems, spec
from openhealth_ml.detection import boxes_from_mask
from openhealth_ml.explore import DatasetExplorer
from openhealth_ml.images import NORMAL, false_alarms, near_copies, score_image, share_interval, split_groups
from openhealth_ml.images import summarise as summarise_images
from openhealth_ml.measures import best_by_measure, measure
from openhealth_ml.playbook import ALGORITHMS, APPROACHES, Plan, Profile, candidates, describe, look_at, plan
from openhealth_ml.promote import QualityGates, ReleaseManager
from openhealth_ml.report import ModelReport
from openhealth_ml.topics import Rebalanced, verdict
from openhealth_ml.tracking import version_of
from openhealth_ml.train import ClinicalTrainer, folds, pick_threshold, reference_profile, sex_gap, simplest_good
from openhealth_ml.vision import ScanPipeline, score, split_patients, summarise, tumour_slices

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


def test_threshold_never_clears_someone_more_likely_ill_than_healthy() -> None:
    y = np.repeat([0, 1], 100)
    p = np.concatenate([np.linspace(0, 0.1, 100), np.linspace(0.9, 1, 100)])
    assert pick_threshold(y, p, 0.9) == 0.5


def test_typical_means_typical_of_healthy_people() -> None:
    df = _people("spine", 300).iloc[lambda d: np.flatnonzero((d["target"] == 1) | (d.index < 60))]
    reference = reference_profile("spine", df, df["target"], 5)["pelvic_incidence"]
    healthy = df.loc[df["target"] == 0, "pelvic_incidence"]
    assert reference["typical"] == healthy.median() < df["pelvic_incidence"].median()
    assert healthy.min() < reference["healthy"][0] < reference["healthy"][1] < healthy.max()


def test_ten_of_ten_is_not_certainty() -> None:
    low, high = share_interval(10, 10)
    assert 0.7 < low < 0.75 and high == 1


def test_false_alarms_in_healthy_videos_are_disclosed() -> None:
    videos = [{"label": NORMAL, "tracks": 0}, {"label": NORMAL, "tracks": 5}, {"label": "polyp", "tracks": 3}]
    assert false_alarms(videos) == ["It marked 5 spots that were not there in 1 of 2 test videos of healthy people."]
    assert false_alarms(videos[:1]) == []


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


def test_copies_of_an_image_are_grouped_even_after_resizing() -> None:
    noise = np.random.default_rng(1).integers(0, 255, (2, 12, 12), np.uint8)
    first, other = (Image.fromarray(n).resize((300, 300)) for n in noise)
    a, b, c = near_copies([first, first.resize((200, 210)), other])
    assert a == b != c


def test_groups_are_split_once_with_every_label_on_each_side() -> None:
    labels = {i: NORMAL if i < 40 else "polyp" for i in range(100)}
    side = split_groups(labels, 42)
    assert side.keys() == labels.keys() and side == split_groups(labels, 42)
    assert [sum(s == "test" and labels[g] == k for g, s in side.items()) for k in (NORMAL, "polyp")] == [8, 12]


def test_image_scoring_wants_the_right_place_and_the_right_kind() -> None:
    box, away = (0.1, 0.1, 0.4, 0.4), (0.6, 0.6, 0.9, 0.9)
    lump = {"label": "malignant", "boxes": [box]}
    rows = [
        score_image(lump, [Detection(0, box, 0.8, (0.1, 0.8))], 0.5, 0.5),
        score_image(lump, [Detection(0, away, 0.8, (0.8, 0.1))], 0.5, 0.5),
        score_image({"label": NORMAL, "boxes": []}, [Detection(0, box, 0.4, (0.4, 0.1))], 0.5, 0.5),
    ]
    summary = summarise_images(rows, ("benign", "malignant"))
    assert summary["sensitivity"] == 0.5 and summary["malignant_caught"] == 0.5
    assert summary["specificity"] == 1 and summary["false_boxes_per_image"] == pytest.approx(1 / 3)


def test_image_models_have_their_own_gates() -> None:
    evaluation = {"sensitivity": 0.9, "specificity": 0.9, "mean_iou": 0.7, "malignant_caught": 0.6}
    failed = [c["name"] for c in QualityGates(PARAMS).check(evaluation, None, "breast-lump") if not c["passed"]]
    assert failed == ["min_malignant_caught"]


def _people(disease_id: str, n: int = 160) -> pd.DataFrame:
    """Made-up people inside the limits of the form. The first number is higher in those with the condition."""
    rng = np.random.default_rng(1)
    target = np.arange(n) % 2
    df = pd.DataFrame({TARGET: target})
    numeric = [f for f in spec(disease_id).features if f.options is None]
    for f in spec(disease_id).features:
        if f.options:
            df[f.name] = rng.choice([o.value for o in f.options], n)
        else:
            lift = 0.3 * target if f is numeric[0] else 0
            df[f.name] = f.min + (f.max - f.min) * np.clip(rng.uniform(0.2, 0.5, n) + lift, 0, 1)
    return df


@pytest.mark.parametrize("disease_id", DATASETS)
def test_engineered_inputs_use_only_what_the_form_asks_for(disease_id) -> None:
    x = _people(disease_id)[feature_names(disease_id)].astype(float)
    out = DerivedFeatures(disease_id).fit(x).transform(x)
    assert list(out.columns) == [*x.columns, *(d.name for d in DERIVED.get(disease_id, []))]
    assert not np.isinf(out.to_numpy()).any()


def test_a_zero_below_the_line_becomes_a_gap_not_an_error() -> None:
    x = _people("hepatitis-c")[feature_names("hepatitis-c")].astype(float)
    x.loc[0, "ALT"] = 0
    assert np.isnan(DerivedFeatures("hepatitis-c").fit(x).transform(x).loc[0, "ast_alt"])


def test_tuning_must_earn_its_place() -> None:
    rng = np.random.default_rng(0)
    base, noise = rng.uniform(0, 0.2, 300), rng.normal(0, 0.1, 300)
    untuned, tuned = ("usual", "a", 0), ("usual", "a", 1)
    assert simplest_good({untuned: base, tuned: base + noise - noise.mean() - 0.001}) == untuned
    assert simplest_good({untuned: base, tuned: base - 0.05 + noise / 10}) == tuned


def _difficult(n: int = 400) -> tuple[pd.DataFrame, pd.Series]:
    """A dataset with every problem the playbook knows."""
    rng = np.random.default_rng(3)
    y = pd.Series((np.arange(n) % 8 == 0).astype(int))
    tail = np.exp(rng.normal(0, 1.2, n))
    x = pd.DataFrame({"tail": tail, "twin": tail * 2 + rng.normal(0, 0.01, n), "calm": rng.normal(0, 1, n) + y})
    x.loc[:59, "calm"] = np.nan
    return x, y


def test_the_profile_names_what_is_difficult() -> None:
    x, y = _difficult()
    seen = look_at(x, y)
    assert (seen.people, seen.smaller_group) == (400, 50)
    assert set(seen.gaps) == {"calm"} and set(seen.long_tails) == {"tail", "twin"} == set(seen.extremes)
    assert seen.repeats == [("tail", "twin")]


def test_the_profile_counts_people_not_recordings() -> None:
    x, y = _difficult()
    seen = look_at(pd.concat([x] * 3), pd.concat([y] * 3), pd.Series(np.tile(np.arange(400), 3), index=pd.concat([x] * 3).index))
    assert (seen.rows, seen.people, seen.smaller_group) == (1200, 400, 50)


def test_the_plan_follows_the_profile_and_always_keeps_the_plain_version() -> None:
    x, y = _difficult()
    todo = plan(look_at(x, y), "none")
    assert set(todo.preparations) == {"repeats", "tails", "extremes", "scale", "fill"}
    assert all(todo.preparations[k][0] is None for k in ("repeats", "tails", "extremes"))
    assert set(todo.algorithms) == set(ALGORITHMS)
    tried = candidates(todo, 0)
    assert todo.approaches == list(APPROACHES)
    assert {(how, name, 0) for how in APPROACHES for name in ALGORITHMS} <= set(tried)
    assert len(tried) == len(APPROACHES) * len(ALGORITHMS) * (todo.trials + 1)
    assert plan(look_at(x, pd.Series(np.arange(400) % 2)), "none").approaches == ["usual"]

    few = plan(look_at(x[:160], y[:160]), "none")
    assert few.algorithms == ["logistic_regression", "random_forest"] and few.trials < todo.trials


def test_every_planned_pipeline_can_be_trained_saved_and_described() -> None:
    x, y = _difficult()
    tried = candidates(plan(look_at(x, y), "none"), 0)
    for how, name, number in list(tried)[::29]:
        made = tried[how, name, number].fit(x, y)
        again = pickle.loads(pickle.dumps(made))
        assert np.array_equal(made.predict_proba(x), again.predict_proba(x))
        assert set(describe(made)["settings"]) == set(ALGORITHMS[name].settings) and describe(made)["approach"] == how


@pytest.mark.parametrize("how", ["weights", "copies", "blends", "thinned"])
def test_evening_out_the_groups_leaves_the_risk_honest(how) -> None:
    rng = np.random.default_rng(0)
    y = (rng.uniform(size=4000) < 0.1).astype(int)
    x = rng.normal(size=(4000, 2)) + y[:, None]
    p = Balanced(LogisticRegression(), how).fit(x, y).predict_proba(x)[:, 1]
    assert p.mean() == pytest.approx(y.mean(), abs=0.02)


def test_accuracy_can_prefer_the_model_that_finds_nobody() -> None:
    y = np.r_[np.ones(10, int), np.zeros(90, int)]
    useful, useless = np.where(y == 1, 0.6, 0.1), np.full(100, 0.1)
    useful[10:25] = 0.55
    rows = {"useful": measure(y, useful, useful >= 0.5, 0.5), "useless": measure(y, useless, useless >= 0.5, 0.5)}
    best = best_by_measure(rows)
    assert best["accuracy"] == ["useless"] and best["brier"] == best["sensitivity"] == ["useful"]


def test_preparation_learns_only_from_the_people_it_is_fitted_on() -> None:
    x, _ = _difficult()
    assert ShortenTails().fit(x).long_ == ["tail", "twin"]
    assert list(DropRepeats().fit(x).transform(x)) == ["tail", "calm"]
    pulled = PullInExtremes(0.05).fit(x)
    assert pulled.transform(x * 100)["tail"].max() == x["tail"].quantile(0.95)


@pytest.mark.parametrize("how", ["copies", "blends", "thinned"])
def test_balancing_evens_the_groups_and_invents_nothing_outside_them(how) -> None:
    seen = {}

    class Spy(LogisticRegression):
        def fit(self, x, y):
            seen.update(x=x, y=y)
            return super().fit(x, y)

    x, y = _difficult()
    x = x.fillna(0).to_numpy()
    Rebalanced(Spy(), how).fit(x, y)
    assert seen["y"].mean() == 0.5
    rare = seen["x"][seen["y"] == 1]
    assert (rare >= x[y == 1].min(axis=0)).all() and (rare <= x[y == 1].max(axis=0)).all()


def test_a_tiny_change_is_not_called_better() -> None:
    assert verdict({"gain": 0.0004, "low": 0.0001, "high": 0.0008}) == "no clear difference"
    assert verdict({"gain": 0.02, "low": -0.001, "high": 0.04}) == "no clear difference"
    assert verdict({"gain": 0.02, "low": 0.01, "high": 0.04}) == "better"
    assert verdict({"gain": -0.02, "low": -0.03, "high": -0.01}) == "worse"


def test_the_explorer_finds_the_input_that_matters_and_counts_people_once() -> None:
    df = _people("spine")
    df["slip"] = df["pelvic_radius"]
    df.loc[:39, "pelvic_tilt"] = np.nan
    explorer = DatasetExplorer("spine", pd.concat([df.assign(**{GROUP: range(len(df))})] * 3))
    report = explorer.report()
    first = report["features"][0]
    assert (report["rows"], report["people"]) == (480, 160)
    assert first["name"] == "pelvic_incidence" and first["differs"]
    assert {(o["a"], o["b"]) for o in report["overlapping"]} == {("pelvic_radius", "slip")}
    assert any("Often missing: Pelvic tilt (25%)" in o for o in explorer.observations(report))


def test_a_report_covers_a_model_from_data_to_limits(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("openhealth_ml.train.JOBS", 1)
    monkeypatch.setattr("openhealth_ml.train.BASELINE", ("logistic_regression",))
    monkeypatch.setattr("openhealth_ml.train.plan", lambda *_: Plan(["logistic_regression"], 2, {}, ["a note"]))
    monkeypatch.chdir(tmp_path)
    df = _people("spine")
    df.to_csv("spine.csv", index=False)
    _, manifest = ClinicalTrainer("spine", PARAMS | {"cv": {"outer_folds": 3, "inner_folds": 2}}).train(tmp_path / "spine.csv")
    assert manifest["evaluation"]["roc_auc"] > 0.9
    assert next(iter(manifest["evaluation"]["importance"])) == "pelvic_incidence"
    confusion = manifest["evaluation"]["confusion"]
    assert sum(confusion.values()) == len(df)

    (tmp_path / "models" / "spine").mkdir(parents=True)
    (tmp_path / "models" / "spine" / "manifest.json").write_text(json.dumps(manifest | {"version": "abc"}))
    explorer = DatasetExplorer("spine", df)
    report = explorer.report()
    out = tmp_path / "reports" / "spine" / "data"
    explorer.draw(out)
    (out / "eda.json").write_text(json.dumps(report | {"observations": explorer.observations(report)}))
    ModelReport("spine", PARAMS, {"clinical": [], "spine": [{"saw": "a | b", "did": "c", "result": "d"}]}).write()
    text = (tmp_path / "reports" / "spine" / "README.md").read_text(encoding="utf8")
    titles = ["Data", "What the data shows", "Decisions", "Model", "Results", "Quality gates", "Limits", "Rebuild"]
    assert [f"## {i}. {t}" in text for i, t in enumerate(titles, start=1)] == [True] * 8
    assert "a \\| b" in text
    for image in ("data/distributions.png", "data/correlation.png", "performance.png", "importance.png"):
        assert image in text and (tmp_path / "reports" / "spine" / image).stat().st_size > 0


def test_the_front_page_lists_what_is_served_and_what_is_not(monkeypatch) -> None:
    from types import SimpleNamespace

    from openhealth_ml import report

    scores = {"evaluation": {"sensitivity": 0.9, "specificity": 0.8}}
    monkeypatch.setattr(report, "on_duty", lambda d: scores if d == "diabetes" else None)
    missed = [{"name": "min_roc_auc", "passed": False}, {"name": "min_sensitivity", "passed": True}]
    rows = [SimpleNamespace(disease_id=d, name=d, manifest=scores, gates=missed) for d in ("diabetes", "brain-tumor")]
    page = report.front_page(f"before\n{report.START}old\n{report.END}\nafter", rows)
    assert page.startswith("before\n") and page.endswith("\nafter") and "old" not in page
    assert "| [diabetes](ml/reports/diabetes/README.md) | 90% | 80% | on |" in page
    assert "off, missed its limit for ROC AUC |" in page
    assert report.front_page(page, rows) == page


def test_support_vector_machines_are_left_out_only_for_large_datasets():
    small = Profile(5000, 5000, 1000, 0.2, {}, {}, {}, [])
    assert "support_vector_machine" in plan(small, "sepsis").algorithms
    large = plan(replace(small, people=5001, rows=5001), "sepsis")
    assert set(ALGORITHMS) - set(large.algorithms) == {"support_vector_machine"}


def test_only_an_interrupted_training_with_the_same_data_and_settings_goes_on(tmp_path):
    settings = {"image_size": 416, "batch": 12, "epochs": 60}
    pipeline = ScanPipeline.__new__(ScanPipeline)
    pipeline.settings, pipeline.data_dir = settings, tmp_path
    last = tmp_path / "last.pt"
    (tmp_path / "data.yaml").write_text("")
    assert not pipeline.unfinished(last)

    def saved(epoch: int, size: int = 416) -> bool:
        torch.save({"epoch": epoch, "train_args": {"imgsz": size, "batch": 12, "epochs": 60}}, last)
        return pipeline.unfinished(last)

    assert saved(7)
    assert not saved(-1)
    assert not saved(7, size=512)
    saved(7)
    os.utime(last, (0, 0))  # older than the data
    assert not pipeline.unfinished(last)


def test_an_organ_alone_is_not_taken_for_a_tumour():
    """Each outline is as bright as can be, so a kidney alone has the value that a tumour has next to a kidney."""

    def outline(organ: bool, tumour: bool) -> np.ndarray:
        o = np.zeros((20, 20), np.uint8)
        o[2:10, 2:10] = 127 * organ
        o[8:16, 8:16] = np.where(tumour, 254, o[8:16, 8:16])
        return o if tumour else o * 2

    order = [(0, 0), (1, 0), (1, 0), (1, 1), (1, 1), (0, 1), (0, 1), (0, 0), (1, 0)]
    found = tumour_slices([outline(*o) for o in order], 254)
    assert found == [False, False, False, True, True, True, True, False, False]
