"""Looks at a collection of pictures and works out by itself which topics apply and what to try for each.

    look_at(table) -> Profile -> plan(profile) -> Plan -> photo_train searches it

As with values, the rules only open options. The usual approach always competes, and people held back decide.
"""

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import ParameterSampler, StratifiedGroupKFold, cross_val_predict

UNEVEN_TIMES = 2.0  # the largest kind has this many times the pictures of the smallest
UNEVEN_LIGHT = 0.05
FEW = 1000
SMALL = 10_000
GIVEAWAY = 0.65

USUAL = "usual"
APPROACHES = {
    USUAL: "Learn from the pictures as they are",
    "weights": "Mistakes on rare kinds count more",
    "copies": "Rare kinds are shown more often",
    "focus": "Pictures it already gets right count less (focal loss)",
}
NETWORKS = {
    "resnet18": "Small and old, a sturdy starting point",
    "efficientnet_b0": "Small and efficient",
    "convnext_tiny": "Larger and modern",
}


@dataclass(frozen=True)
class Recipe:
    """Everything that decides how one network is trained."""

    approach: str = USUAL
    network: str = "resnet18"
    size: int = 224
    variation: str = "light"  # how much pictures are varied: none, light or strong
    even_light: bool = False
    learning_rate: float = 3e-4
    weight_decay: float = 0.05
    smoothing: float = 0.0

    def but(self, **changes: Any) -> "Recipe":
        return Recipe(**(asdict(self) | changes))


@dataclass(frozen=True)
class Profile:
    pictures: int
    people: int
    kinds: dict[str, int]
    sizes: list[int]
    light_spread: float  # how much brightness differs from picture to picture
    giveaway: float  # how well file size and brightness alone tell ill from healthy; 0.5 is not at all

    @property
    def times(self) -> float:
        return max(self.kinds.values()) / min(self.kinds.values())


def look_at(table: pd.DataFrame, sizes: list[int], flagged: set[str]) -> Profile:
    """Uses the training people only."""
    x = table[["width", "height", "brightness", "contrast", "filled"]].to_numpy(float)
    y = table["kind"].isin(flagged).to_numpy(int)
    p = cross_val_predict(HistGradientBoostingClassifier(max_iter=60, random_state=0), x, y, groups=table["person"],
                          cv=StratifiedGroupKFold(4, shuffle=True, random_state=0), method="predict_proba")[:, 1]  # fmt: skip
    return Profile(
        pictures=len(table),
        people=table["person"].nunique(),
        kinds=table["kind"].value_counts().to_dict(),
        sizes=sizes,
        light_spread=float(table["brightness"].std()),
        giveaway=float(roc_auc_score(y, p)),
    )


@dataclass(frozen=True)
class Plan:
    approaches: list[str]
    settings: dict[str, list[Any]]
    trials: int  # tuning runs per approach
    base: Recipe
    topics: list[dict[str, Any]] = field(default_factory=list)  # every topic, whether it applies, and why


def plan(profile: Profile, approaches_tried: int = len(APPROACHES), trials: int = 5) -> Plan:
    """`approaches_tried` and `trials` keep the search short where earlier models showed that more of it changes nothing."""
    topics = []

    def topic(name: str, applies: bool, why: str) -> bool:
        topics.append({"topic": name, "applies": applies, "why": why})
        return applies

    base = Recipe(size=224 if 224 in profile.sizes else max(profile.sizes))
    settings: dict[str, list[Any]] = {"learning_rate": [1e-4, 3e-4, 1e-3], "weight_decay": [0.01, 0.05], "smoothing": [0.0, 0.1]}
    topic("Which network", True, f"There is no single best one, so {len(NETWORKS)} are compared for every approach.")

    smallest = min(profile.kinds.values())
    uneven = topic("Uneven kinds", profile.times >= UNEVEN_TIMES,
                   f"The largest kind has {profile.times:.1f} times as many pictures as the smallest.")  # fmt: skip
    approaches = list(APPROACHES)[:approaches_tried] if uneven else [USUAL]

    if topic(
        "Picture size", len(profile.sizes) > 1, f"The originals are large enough for {', '.join(map(str, profile.sizes))} pixels."
    ):
        settings["size"] = [s for s in profile.sizes if s >= base.size] if len(profile.sizes) > 2 else profile.sizes
    if topic("Varying the pictures", profile.pictures < SMALL or smallest < FEW,
             f"{profile.pictures:,} pictures to learn from, {smallest:,} of the rarest kind."):  # fmt: skip
        settings["variation"] = ["light", "strong"]
    if topic("Uneven light", profile.light_spread >= UNEVEN_LIGHT,
             f"Average brightness differs by {profile.light_spread:.0%} of the full range from picture to picture."):  # fmt: skip
        settings["even_light"] = [False, True]
    topic("Hidden giveaways", profile.giveaway >= GIVEAWAY,
          f"File size and brightness alone tell ill from healthy with ROC AUC {profile.giveaway:.2f} (0.50 is guessing).")  # fmt: skip
    return Plan(approaches, settings, trials, base, topics)


def draws(todo: Plan, seed: int) -> list[dict[str, Any]]:
    """The same settings are tried for every approach."""
    size = int(np.prod([len(v) for v in todo.settings.values()]))
    return list(ParameterSampler(todo.settings, min(todo.trials, size), random_state=seed))
