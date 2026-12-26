"""Raw sources and the code that maps each one onto the serving feature contract."""

import io
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from app.detectors.catalog import DEFINITIONS
from app.domain.schemas import DiseaseSpec

UCI = "https://archive.ics.uci.edu/ml/machine-learning-databases"
UCI_ZIP = "https://archive.ics.uci.edu/static/public"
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


def _only(path: Path) -> pd.DataFrame:
    """The table in a ZIP that holds nothing else."""
    with ZipFile(path) as archive, archive.open(archive.namelist()[0]) as fh:
        return pd.read_csv(fh)


def _yes(values: pd.Series, yes: str = "yes", no: str = "no") -> pd.Series:
    return values.astype("string").str.strip().map({yes: 1, no: 0}).astype(float)


def _parkinsons(path: Path) -> pd.DataFrame:
    df = _only(path)
    df[TARGET] = df["Status"].astype(int)
    df[GROUP] = df["ID"]  # three recordings of each person
    return df


def _kidney(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    for name in ("htn", "dm", "cad", "pe"):
        df[name] = _yes(df[name])
    df["appet"] = _yes(df["appet"], "poor", "good")
    df.loc[df["sod"] < 90, "sod"] = np.nan  # one person is recorded with 4.5, others with a potassium of 39 and 47
    df.loc[df["pot"] > 10, "pot"] = np.nan
    df[TARGET] = (df["class"].str.strip() == "ckd").astype(int)
    return df


def _stroke(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path).rename(columns={"avg_glucose_level": "glucose"})
    df = df[df["age"] >= 18].copy()
    df["sex"] = df["gender"].map({"Female": 0, "Male": 1})
    df["bmi"] = pd.to_numeric(df["bmi"], errors="coerce")
    df["smoking"] = df["smoking_status"].map({"never smoked": 0, "formerly smoked": 1, "smokes": 2})
    df[TARGET] = df["stroke"]
    return df


def _appendicitis(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df[df["Diagnosis"].notna()].copy()
    signs = ("Lower_Right_Abd_Pain", "Migratory_Pain", "Coughing_Pain", "Nausea", "Loss_of_Appetite",
             "Contralateral_Rebound_Tenderness", "Psoas_Sign")  # fmt: skip
    for name in signs:
        df[name] = _yes(df[name])
    df["Sex"] = df["Sex"].map({"female": 0, "male": 1})
    df["Peritonitis"] = df["Peritonitis"].map({"no": 0, "local": 1, "generalized": 2})
    df["Ketones_in_Urine"] = df["Ketones_in_Urine"].map({"no": 0, "+": 1, "++": 2, "+++": 3})
    df.loc[df["Body_Temperature"] < 34, "Body_Temperature"] = np.nan  # one child is recorded with 26.9
    df[TARGET] = (df["Diagnosis"] == "appendicitis").astype(int)
    return df


def _fetal(path: Path) -> pd.DataFrame:
    with ZipFile(path) as archive, archive.open("CTG.xls") as fh:
        df = pd.read_excel(fh, sheet_name="Raw Data", engine="xlrd")
    df = df[df["NSP"].notna() & df["FileName"].notna()].copy()
    minutes = (df["e"] - df["b"]) / 60
    for name in ("AC", "FM", "UC", "DL", "DP"):  # counts, over pieces of different length
        df[name] = (df[name] / minutes * 10).round(1)
    df[TARGET] = (df["NSP"] > 1).astype(int)
    df[GROUP] = df["FileName"]  # one recording was cut into several pieces
    names = ["LB", "AC", "DL", "DP", "ASTV", "MSTV", "ALTV", "MLTV", "FM", "UC"]
    df[names] = df[names].astype(float)
    return df.drop_duplicates([*names, TARGET])


def _maternal(path: Path) -> pd.DataFrame:
    df = _only(path).drop_duplicates()
    df["BodyTemp"] = ((df["BodyTemp"] - 32) * 5 / 9).round(1)
    df.loc[df["HeartRate"] < 30, "HeartRate"] = np.nan  # recorded as 7
    df[TARGET] = (df["RiskLevel"] == "high risk").astype(int)
    return df


def _pcos(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as archive:
        raw = pd.read_excel(io.BytesIO(archive.read("PCOS_data_without_infertility.xlsx")), sheet_name="Full_new")
    raw.columns = [" ".join(str(c).split()) for c in raw.columns]
    raw = raw.loc[:, ~raw.columns.duplicated()].apply(pd.to_numeric, errors="coerce")
    names = {
        "Age (yrs)": "Age", "BMI": "BMI", "Cycle length(days)": "CycleDays", "Weight gain(Y/N)": "WeightGain",
        "hair growth(Y/N)": "HairGrowth", "Skin darkening (Y/N)": "SkinDarkening", "Hair loss(Y/N)": "HairLoss",
        "Pimples(Y/N)": "Pimples", "AMH(ng/mL)": "AMH",
    }  # fmt: skip
    df = raw[list(names)].rename(columns=names)
    df["Irregular"] = (raw["Cycle(R/I)"] != 2).astype(int)  # 2 is regular
    df[TARGET] = raw["PCOS (Y/N)"].astype(int)
    return df.drop_duplicates()


def _sepsis(path: Path, people: int = 12000, seed: int = 42) -> pd.DataFrame:
    """One moment per person: the hour the makers mark as six hours before sepsis or, for the others, an hour at which someone
    else was about to get it. Otherwise the time already spent in intensive care would give the answer away."""
    names = feature_names("sepsis")
    with ZipFile(path) as archive, archive.open("Dataset.csv") as fh:
        df = pd.read_csv(fh, usecols=[*names, "ICULOS", "SepsisLabel", "Patient_ID"])
    df = df.sort_values(["Patient_ID", "ICULOS"], kind="stable")
    df[names] = df.groupby("Patient_ID")[names].ffill()  # the last known value
    rng = np.random.default_rng(seed)
    chosen = rng.choice(np.sort(df["Patient_ID"].unique()), people, replace=False)
    df = df[df["Patient_ID"].isin(chosen)]
    ill = df[df["SepsisLabel"] == 1].groupby("Patient_ID").head(1)
    rest = df[~df["Patient_ID"].isin(ill["Patient_ID"])]
    stay = rest.groupby("Patient_ID")["ICULOS"].max()
    moments = pd.Series(np.minimum(rng.choice(ill["ICULOS"].to_numpy(), len(stay)), stay.to_numpy()), index=stay.index)
    # The first row at or after the drawn hour.
    rest = rest[rest["ICULOS"] >= rest["Patient_ID"].map(moments)].groupby("Patient_ID").head(1)
    df = pd.concat([ill, rest]).sort_values("Patient_ID").rename(columns={"SepsisLabel": TARGET})
    df[TARGET] = df[TARGET].astype(int)
    # In the first hour of a stay there is often nothing to judge yet.
    return df[df[names].notna().sum(axis=1) >= 8].drop_duplicates([*names, TARGET])


def _spine(path: Path) -> pd.DataFrame:
    names = ["pelvic_incidence", "pelvic_tilt", "lumbar_lordosis", "sacral_slope", "pelvic_radius", "slip"]
    with ZipFile(path) as archive, archive.open("column_2C.dat") as fh:
        df = pd.read_csv(fh, sep=" ", header=None, names=[*names, "label"])
    df[TARGET] = (df["label"] == "AB").astype(int)
    return df


def _hepatitis_c(path: Path) -> pd.DataFrame:
    with ZipFile(path) as archive, archive.open("hcvdat0.csv") as fh:
        df = pd.read_csv(fh, index_col=0)
    df = df[df["Category"] != "0s=suspect Blood Donor"].copy()  # neither healthy nor diagnosed
    df["Sex"] = df["Sex"].map({"f": 0, "m": 1})
    df[TARGET] = (df["Category"] != "0=Blood Donor").astype(int)
    return df


def _thyroid(path: Path) -> pd.DataFrame:
    columns = {
        0: "age",
        1: "sex",
        2: "on_thyroxine",
        6: "pregnant",
        7: "thyroid_surgery",
        17: "TSH",
        19: "T3",
        21: "TT4",
        23: "T4U",
        25: "FTI",
    }
    with ZipFile(path) as archive:
        lines = [line for name in ("allhypo.data", "allhypo.test") for line in archive.read(name).decode().splitlines()]
    # Each line ends in ".|record number".
    raw = pd.DataFrame([line.split("|")[0].rstrip(".").split(",") for line in lines])
    df = raw[list(columns)].rename(columns=columns)
    df = df.apply(lambda c: pd.to_numeric(c.map({"F": 0, "M": 1, "f": 0, "t": 1}).fillna(c), errors="coerce"))
    df.loc[df["age"] > 120, "age"] = np.nan  # one person is recorded as 455
    df[TARGET] = raw[29].str.endswith("hypothyroid").astype(int)
    return df.drop_duplicates()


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
            "Parkinson Dataset with Replicated Acoustic Features (Naranjo et al. 2016)",
            f"{UCI_ZIP}/489/parkinson+dataset+with+replicated+acoustic+features.zip",
            "d82f569bacd50b9f49f6d59e9155a3c318c08e50b137b09423ea5eeed2c92ef5",
            _parkinsons,
            "240 voice recordings of 80 people aged over 50 in Spain, half of them with Parkinson's disease",
            (
                "Half the people in the data were ill, far more than in real life, so healthy people are flagged too often.",
                "Eighty people are few. A cold, smoking or another voice problem was not tested.",
            ),
        ),
        Dataset(
            "kidney-disease",
            "UCI Chronic Kidney Disease",
            f"{UCI_ZIP}/336/data.csv",
            "0eeea8d17f5ad8792d854999d6ddf1602ec4e116616f6ccdfdaef0ba8109e694",
            _kidney,
            "400 people at one hospital in Tamil Nadu, India, 250 of them with chronic kidney disease",
            (
                "Most patients had advanced disease and the others were healthy. It would do worse on early disease.",
                "Tests are missing much more often for the ill, so part of the result may come from who was tested for what.",
            ),
        ),
        Dataset(
            "stroke-risk",
            "Stroke Prediction Dataset",
            "https://huggingface.co/datasets/Nnaodeh/Stroke_Prediction_Dataset/resolve/main/Healthcare-stroke-data.csv",
            "644d473b05d2797006bd94865e4f8bb057f0c721617911613c82c8fcfc707420",
            _stroke,
            "about 4,250 adults, 6% of whom had had a stroke",
            (
                "Age does nearly all the work: on its own it separates the groups almost as well as everything together.",
                "The data shows who had already had a stroke, not who will have one.",
                "Its makers do not say which hospital or country it comes from.",
            ),
        ),
        Dataset(
            "appendicitis",
            "Regensburg Pediatric Appendicitis (Marcinkevics et al. 2023)",
            f"{UCI_ZIP}/938/data.csv",
            "199553cdbc1eec4f6e59ef48d6a911c979a11fe214280d5582ea3f7cb72fce72",
            _appendicitis,
            "780 children with suspected appendicitis at one hospital in Regensburg, Germany",
            (
                "Children who were not operated on were diagnosed by a score that uses some of the same signs.",
                "All of them were already in hospital with tummy pain. It is not meant for children without pain, or for adults.",
            ),
        ),
        Dataset(
            "fetal-health",
            "UCI Cardiotocography",
            f"{UCI_ZIP}/193/cardiotocography.zip",
            "ba2853564e282779907242b7bd8a83265d9fc4e79bb008573967daa16677bb6c",
            _fetal,
            "about 2,100 pieces of heartbeat recordings from Porto, Portugal, judged by three obstetricians",
            (
                "It repeats the judgement of three doctors about the recording. It does not know how the babies were after birth.",
                "The measurements come from one program, SisPorto. Other machines may measure differently.",
            ),
        ),
        Dataset(
            "maternal-risk",
            "UCI Maternal Health Risk",
            f"{UCI_ZIP}/863/maternal+health+risk.zip",
            "84f0de0d647bb217ff7224ff265afadf27eb65c5483baaf1cfcc59abadeb75b1",
            _maternal,
            "452 different records of pregnant women from rural Bangladesh",
            (
                "More than half of the published rows are copies and were left out. Results quoted elsewhere usually include them.",
                "The data does not say how the risk was decided. It may largely follow from blood pressure and blood sugar.",
            ),
        ),
        Dataset(
            "sepsis",
            "PhysioNet Challenge 2019 (Reyna et al.)",
            "https://www.kaggle.com/api/v1/datasets/download/salikhussaini49/prediction-of-sepsis",
            "1a0eb8040c76fdab84ee6c7dd6afdab4ad457a33d363cb7e4e200af713345897",
            _sepsis,
            "10,257 people in intensive care at two US hospitals, chosen at random from 40,336",
            (
                "It only fits people who are already in intensive care.",
                "Sepsis is hard to see six hours ahead. Many alarms are false, and it misses some people.",
            ),
        ),
        Dataset(
            "pcos",
            "Polycystic ovary syndrome (Kottarathil 2020)",
            "https://www.kaggle.com/api/v1/datasets/download/prasoonkottarathil/polycystic-ovary-syndrome-pcos",
            "380ce7ff504cb8aa89349a251c64841a09aadbfe410627df94e6a62e67a23891",
            _pcos,
            "540 women who were seen at ten hospitals in Kerala, India",
            (
                "Irregular periods and extra hair are part of how doctors define the condition, so good results are partly built in.",
                "The women were seen in fertility clinics. Among all women the condition is rarer, and more flags would be wrong.",
                "It leaves out the number of follicles, which an ultrasound would add.",
            ),
        ),
        Dataset(
            "spine",
            "UCI Vertebral Column",
            f"{UCI_ZIP}/212/vertebral+column.zip",
            "899ed1d137ceb4c36d59fa35f3cbab39ec3b78fd3ca1fdaf2fae155459c1372f",
            _spine,
            "310 orthopaedic patients in Lyon, France: 100 with a normal spine, 60 with a slipped disc, 150 with a slipped vertebra",
            (
                "Two thirds of the patients had a spine problem, so it flags more often than it should in the general public.",
                "It says that the shape is unusual, not which problem it is.",
            ),
        ),
        Dataset(
            "hepatitis-c",
            "UCI HCV data",
            f"{UCI_ZIP}/571/hcv+data.zip",
            "0fafa2c4ae94db98b95f35cd41e9f4cedbd1e105282ab0cd7b5ed3effe5a05d8",
            _hepatitis_c,
            "533 blood donors and 75 patients with hepatitis C, at one hospital in Germany",
            (
                "The healthy people are blood donors, fitter than average. Other liver problems may be flagged as hepatitis C.",
                "Only 75 people in the data have the disease.",
            ),
        ),
        Dataset(
            "thyroid-function",
            "UCI Thyroid Disease (Garavan Institute)",
            f"{UCI_ZIP}/102/thyroid+disease.zip",
            "a0982569a7442c03a20815db58f271245e7a111b10ac46f6c6b5fa6feee4c1f4",
            _thyroid,
            "about 3,700 thyroid tests from a Sydney hospital in the 1980s, 8% of them with an underactive thyroid",
            (
                "The diagnoses were largely based on the same hormone levels, so these results look better than they are.",
                "It looks for an underactive thyroid only, not an overactive one.",
                "Some people may appear more than once; the data does not say.",
            ),
        ),
    )
}


def spec(disease_id: str) -> DiseaseSpec:
    return next(d for d in DEFINITIONS if d.id == disease_id)


def feature_names(disease_id: str) -> list[str]:
    return [f.name for f in spec(disease_id).features]


def field_labels(disease_id: str) -> dict[str, str]:
    """Some forms use a label twice ("Area" for the average and the largest cells), so those get their group as well."""
    fields = spec(disease_id).features
    seen = [f.label for f in fields]
    return {f.name: f"{f.label} ({f.group.lower()})" if seen.count(f.label) > 1 else f.label for f in fields}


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
