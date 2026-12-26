"""Inputs worked out from the ones a person enters, such as the AST/ALT ratio.

It lives beside the catalog because serving has to compute them exactly as training did: the step is saved inside the model.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

Columns = pd.DataFrame


@dataclass(frozen=True)
class Derived:
    name: str
    why: str
    compute: Callable[[Columns], pd.Series]


def _ratio(top: pd.Series, bottom: pd.Series) -> pd.Series:
    return top / bottom.where(bottom.abs() > 1e-6)


DERIVED: dict[str, list[Derived]] = {
    "heart-disease": [
        Derived(
            "heart_rate_reached",
            "Peak heart rate as a share of what is expected for the age (220 - age)",
            lambda d: _ratio(d["thalach"], 220 - d["age"]),
        ),
        Derived("strain_per_beat", "ST depression relative to the peak heart rate", lambda d: _ratio(d["oldpeak"], d["thalach"])),
    ],
    "diabetes": [
        Derived(
            "insulin_resistance", "Glucose times insulin, the core of the HOMA-IR index", lambda d: d["Glucose"] * d["insulin"] / 405
        ),
        Derived("glucose_bmi", "High sugar matters more with high body weight", lambda d: d["Glucose"] * d["BMI"] / 1000),
    ],
    "breast-cancer": [
        Derived("texture_spread", "Largest texture against the average", lambda d: _ratio(d["texture_worst"], d["texture_mean"])),
        Derived(
            "dent_spread", "The same for dents in the outline", lambda d: _ratio(d["concave_points_worst"], d["concave_points_mean"])
        ),
    ],
    "liver-disease": [
        Derived(
            "ast_alt",
            "The De Ritis ratio, which helps tell causes of liver damage apart",
            lambda d: _ratio(d["Aspartate_Aminotransferase"], d["Alamine_Aminotransferase"]),
        ),
        Derived(
            "direct_share",
            "Share of bilirubin already processed by the liver",
            lambda d: _ratio(d["Direct_Bilirubin"], d["Total_Bilirubin"]),
        ),
        Derived("globulin", "Total protein minus albumin", lambda d: d["Total_Protiens"] - d["Albumin"]),
    ],
    "kidney-disease": [
        Derived(
            "urea_creatinine",
            "Urea against creatinine, which helps tell kidney disease from dehydration",
            lambda d: _ratio(d["bu"], d["sc"]),
        ),
    ],
    "stroke-risk": [
        Derived(
            "burden",
            "How many of high blood pressure, heart disease and current smoking someone has",
            lambda d: d["hypertension"] + d["heart_disease"] + (d["smoking"] == 2),
        ),
    ],
    "appendicitis": [
        Derived(
            "neutrophils",
            "The number of neutrophils, from their share of the white blood cells",
            lambda d: d["WBC_Count"] * d["Neutrophil_Percentage"] / 100,
        ),
    ],
    "fetal-health": [
        Derived("stillness", "Time with too little variability of either kind", lambda d: d["ASTV"] + d["ALTV"]),
    ],
    "maternal-risk": [
        Derived("pulse_pressure", "Upper minus lower blood pressure", lambda d: d["SystolicBP"] - d["DiastolicBP"]),
    ],
    "sepsis": [
        Derived(
            "shock_index",
            "Heart rate against blood pressure, which rises as the circulation fails",
            lambda d: _ratio(d["HR"], d["SBP"]),
        ),
        Derived("urea_creatinine", "Urea against creatinine", lambda d: _ratio(d["BUN"], d["Creatinine"])),
    ],
    "spine": [
        Derived(
            "lordosis_mismatch",
            "Pelvic incidence minus lumbar lordosis, which surgeons use to judge balance",
            lambda d: d["pelvic_incidence"] - d["lumbar_lordosis"],
        ),
        Derived(
            "tilt_share",
            "Share of the pelvic angle that comes from tilting",
            lambda d: _ratio(d["pelvic_tilt"], d["pelvic_incidence"]),
        ),
    ],
    "hepatitis-c": [
        Derived("ast_alt", "The De Ritis ratio, which rises with scarring", lambda d: _ratio(d["AST"], d["ALT"])),
        Derived("globulin", "Total protein minus albumin, raised in long-term infection", lambda d: d["PROT"] - d["ALB"]),
    ],
    "thyroid-function": [
        Derived(
            "tsh_t4",
            "TSH relative to T4: they move in opposite directions when the thyroid fails",
            lambda d: _ratio(np.log1p(d["TSH"]), d["TT4"]),
        ),
    ],
}


class DerivedFeatures(BaseEstimator, TransformerMixin):
    """Adds the derived inputs. Learns nothing, so it cannot leak."""

    def __init__(self, disease_id: str) -> None:
        self.disease_id = disease_id

    def fit(self, x: Columns, y: Any = None) -> "DerivedFeatures":
        self.columns_ = [*x.columns, *(d.name for d in DERIVED.get(self.disease_id, []))]
        return self

    def transform(self, x: Columns) -> Columns:
        added = {d.name: d.compute(x) for d in DERIVED.get(self.disease_id, [])}
        return x.assign(**added)[self.columns_]

    def get_feature_names_out(self, input_features: Any = None) -> np.ndarray:
        return np.array(self.columns_, dtype=object)
