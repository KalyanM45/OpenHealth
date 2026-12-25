"""Raw sources and the code that maps each one onto the serving feature contract."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from app.detectors.catalog import DEFINITIONS
from app.domain.schemas import DiseaseSpec

UCI = "https://archive.ics.uci.edu/ml/machine-learning-databases"
TARGET = "target"
GROUP = "group"


@dataclass(frozen=True)
class Dataset:
    disease_id: str
    title: str
    url: str
    sha256: str
    parse: Callable[[Path], pd.DataFrame]
    population: str
    caveats: tuple[str, ...]


def _heart(path: Path) -> pd.DataFrame:
    names = ["age", "sex", "cp", "trestbps", "chol", "fbs", "restecg", "thalach", "exang", "oldpeak", "slope", "ca", "thal", "num"]
    df = pd.read_csv(path, header=None, names=names, na_values="?")
    # UCI counts chest pain and slope from 1; the form counts from 0.
    df["cp"] -= 1
    df["slope"] -= 1
    df["thal"] = df["thal"].map({3: 2, 6: 1, 7: 3})  # normal, fixed defect, reversible defect
    # `num` is the number of narrowed vessels: 0 means no disease. (The popular Kaggle copy inverts this.)
    df[TARGET] = (df.pop("num") > 0).astype(int)
    return df


def _diabetes(path: Path) -> pd.DataFrame:
    rows = [line.strip() for line in path.read_text().splitlines()]
    body = rows[[r.lower() for r in rows].index("@data") + 1 :]
    names = ["pregnancies", "Glucose", "BloodPressure", "skin_thickness", "insulin", "BMI", "DiabetesPedigreeFunction", "Age"]
    df = pd.DataFrame([r.split(",") for r in body if r and not r.startswith("%")], columns=[*names, TARGET])
    df[TARGET] = (df[TARGET] == "tested_positive").astype(int)
    df[names] = df[names].astype(float)
    # These cannot be zero in a living person; the source used 0 for "not measured".
    unmeasured = ["Glucose", "BloodPressure", "skin_thickness", "insulin", "BMI"]
    df[unmeasured] = df[unmeasured].replace(0, np.nan)
    return df


def _breast(path: Path) -> pd.DataFrame:
    measures = [
        "radius", "texture", "perimeter", "area", "smoothness", "compactness", "concavity", "concave_points", "symmetry",
        "fractal_dimension",
    ]  # fmt: skip
    names = [f"{m}_{stat}" for stat in ("mean", "se", "worst") for m in measures]
    df = pd.read_csv(path, header=None, names=["id", "diagnosis", *names])
    df[TARGET] = (df["diagnosis"] == "M").astype(int)
    return df


def _liver(path: Path) -> pd.DataFrame:
    names = [
        "Age", "Gender", "Total_Bilirubin", "Direct_Bilirubin", "Alkaline_Phosphotase", "Alamine_Aminotransferase",
        "Aspartate_Aminotransferase", "Total_Protiens", "Albumin", "Albumin_and_Globulin_Ratio", "selector",
    ]  # fmt: skip
    df = pd.read_csv(path, header=None, names=names).drop_duplicates()
    df["Gender"] = df["Gender"].map({"Male": 0, "Female": 1})
    df[TARGET] = (df["selector"] == 1).astype(int)
    return df


def _parkinsons(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path).rename(
        columns={"MDVP:Fo(Hz)": "MDVPFO", "MDVP:Fhi(Hz)": "MDVPFHI", "MDVP:Flo(Hz)": "MDVPFLO", "MDVP:Jitter(%)": "MDVPJ"}
    )
    df[TARGET] = df["status"].astype(int)
    # "phon_R01_S07_3" is recording 3 of person S07. People must never straddle a train/test split.
    df[GROUP] = df["name"].str.extract(r"_(S\d+)_", expand=False)
    return df


DATASETS = {
    d.disease_id: d
    for d in (
        Dataset(
            "heart-disease",
            "UCI Heart Disease (Cleveland)",
            f"{UCI}/heart-disease/processed.cleveland.data",
            "a74b7efa387bc9d108d7d0115d831fe9b414b29ae7124f331b622b4efa0427c8",
            _heart,
            "303 patients referred for coronary angiography at the Cleveland Clinic in the 1980s",
            (
                "Everyone in the data had already been referred for angiography, so risk is overstated for the general public.",
                "About two thirds of the patients are men.",
            ),
        ),
        Dataset(
            "diabetes",
            "Pima Indians Diabetes (OpenML 37)",
            "https://www.openml.org/data/download/37/dataset_37_diabetes.arff",
            "4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40",
            _diabetes,
            "768 women aged 21 or over of Pima heritage, near Phoenix, Arizona",
            (
                "Only women of one community with unusually high diabetes rates are represented. Do not rely on it for anyone else.",
                "Insulin is missing for about half of the records and is filled with the median.",
            ),
        ),
        Dataset(
            "breast-cancer",
            "Wisconsin Diagnostic Breast Cancer",
            f"{UCI}/breast-cancer-wisconsin/wdbc.data",
            "d606af411f3e5be8a317a5a8b652b425aaf0ff38ca683d5327ffff94c3695f4a",
            _breast,
            "569 fine-needle aspirates from one Wisconsin hospital",
            ("Measurements come from one lab's image software; other software may produce shifted values.",),
        ),
        Dataset(
            "liver-disease",
            "Indian Liver Patient Dataset",
            f"{UCI}/00225/Indian%20Liver%20Patient%20Dataset%20(ILPD).csv",
            "84feac16488de5cf89bd22bd802c77f25841fe93e9ddd32355683e94d46c3425",
            _liver,
            "583 patients from Andhra Pradesh, India, 71% of them with liver disease",
            (
                "Liver patients outnumber controls, so healthy people are often flagged.",
                "Only about a quarter of the patients are women.",
            ),
        ),
        Dataset(
            "parkinsons",
            "Oxford Parkinson's Disease Detection",
            f"{UCI}/parkinsons/parkinsons.data",
            "a36116c2deac07895b79ce97a2f99a1b3720ac4892995ff5c3b9ccb397ed2bc5",
            _parkinsons,
            "195 voice recordings from 32 people, only 8 of them healthy",
            ("Eight healthy volunteers are far too few to establish how often healthy people are flagged.",),
        ),
    )
}


def spec(disease_id: str) -> DiseaseSpec:
    return next(d for d in DEFINITIONS if d.id == disease_id)


def feature_names(disease_id: str) -> list[str]:
    return [f.name for f in spec(disease_id).features]


def problems(df: pd.DataFrame, disease_id: str) -> list[str]:
    """Contract check: every trained-on value must be one the API would also accept."""
    found: list[str] = []
    for f in spec(disease_id).features:
        if f.name not in df:
            found.append(f"{f.name}: column is missing")
            continue
        values = df[f.name].dropna()
        if values.empty:
            found.append(f"{f.name}: no values")
        elif f.options and not set(values) <= {o.value for o in f.options}:
            found.append(f"{f.name}: codes {sorted(set(values) - {o.value for o in f.options})} are not options in the catalog")
        elif (f.min is not None and values.min() < f.min) or (f.max is not None and values.max() > f.max):
            found.append(f"{f.name}: range {values.min():g}-{values.max():g} is outside the catalog's {f.min:g}-{f.max:g}")
    if TARGET not in df or set(df[TARGET].unique()) != {0, 1}:
        found.append("target: expected both classes, coded 0 and 1")
    if df.duplicated().any():
        found.append(f"{int(df.duplicated().sum())} duplicate rows would leak between folds")
    return found
