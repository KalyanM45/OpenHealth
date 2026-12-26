"""Models that sort pictures. These tests need PyTorch, which only the scan and picture models use."""

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torchvision")

from app.vision.sorter import PhotoSorter, fit_square, probabilities  # noqa: E402

from openhealth_ml.photo_playbook import Profile, Recipe, draws  # noqa: E402
from openhealth_ml.photo_playbook import look_at as look_at_pictures  # noqa: E402
from openhealth_ml.photo_playbook import plan as plan_pictures  # noqa: E402
from openhealth_ml.photo_train import Network, PhotoTrainer, calibrate, vary  # noqa: E402
from openhealth_ml.photos import split_people  # noqa: E402


def _pictures(n: int = 400) -> pd.DataFrame:
    kinds = np.where(np.arange(n) % 10 == 0, "mel", np.where(np.arange(n) % 5 == 1, "bkl", "nv"))
    rng = np.random.default_rng(0)
    facts = {k: rng.uniform(0.4, 0.6, n) for k in ("brightness", "contrast", "filled")}
    return pd.DataFrame(
        {"person": [f"p{i // 2}" for i in range(n)], "kind": kinds, "side": None, "width": 600, "height": 450, **facts}
    )


def test_people_with_several_pictures_stay_on_one_side() -> None:
    table = _pictures()
    side = split_people(table, ["nv", "bkl", "mel"], 42)
    assert side.groupby(table["person"]).nunique().max() == 1 and set(side) == {"train", "val", "test"}
    assert all((side[table["kind"] == "mel"] == s).any() for s in ("train", "val", "test"))
    given = table.assign(side=["test" if i < 40 else None for i in range(400)])
    side = split_people(given, ["nv", "bkl", "mel"], 42)
    assert (side[:40] == "test").all() and "test" not in set(side[40:])


def test_the_picture_topics_choose_themselves() -> None:
    table = _pictures()
    applies = {t["topic"]: t["applies"] for t in plan_pictures(look_at_pictures(table, [128, 224, 320], {"mel"})).topics}
    assert applies["Uneven kinds"] and applies["Picture size"] and not applies["Hidden giveaways"]
    even = Profile(20_000, 900, {"a": 10_000, "b": 10_000}, [128], 0.01, 0.9)
    todo = plan_pictures(even)
    assert todo.approaches == ["usual"] and "size" not in todo.settings and "variation" not in todo.settings
    assert {t["topic"] for t in todo.topics if t["applies"]} == {"Which network", "Hidden giveaways"}
    assert draws(todo, 1) == draws(todo, 1)


@pytest.mark.parametrize("turns", ["none", "mirror", "any"])
def test_varied_pictures_stay_pictures(turns) -> None:
    x = torch.rand(6, 3, 32, 32)
    for how in ("none", "light", "strong"):
        out = vary(x, how, turns)
        assert out.shape == x.shape and 0 <= out.min() and out.max() <= 1


def test_calibration_puts_shares_back_to_how_common_kinds_are() -> None:
    rng = np.random.default_rng(0)
    kind = (rng.uniform(size=3000) < 0.1).astype(int)
    scores = np.column_stack([np.zeros(3000), rng.normal(size=3000) + 2 * kind + 3])  # trained as if both were as common
    p = probabilities(scores, calibrate(scores, kind))
    assert p[:, 1].mean() == pytest.approx(kind.mean(), abs=0.01)


def test_the_exported_network_gives_the_same_answer_and_an_honest_map(tmp_path) -> None:
    recipe = Recipe(size=64, even_light=True)
    model = Network(recipe, 3, pretrained=False).eval()
    PhotoTrainer.export(None, model, recipe, tmp_path / "m.onnx")
    image = np.random.default_rng(0).integers(0, 255, (90, 120), np.uint8)
    maps = PhotoSorter(tmp_path / "m.onnx").maps(image)
    x = torch.from_numpy(fit_square(image, 64)).float()[None, None].expand(1, 3, -1, -1) / 255
    assert maps.mean((1, 2)) == pytest.approx(model(x).mean((2, 3))[0].detach().numpy(), abs=1e-3)
