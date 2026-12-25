"""Every condition OpenHealth covers or plans to cover, ordered from head to toe.

One model per condition, built from its best public data: video or scan stack first, then image, then values.
Training imports this file too, so names, encodings and ranges here are the contract for both sides.
"""

from app.domain.schemas import ClassLabel, DiseaseSpec, FeatureField, FieldOption, Modality, PlannedDisease, Severity


def _c(key: str, name: str, severity: Severity, normal: bool = False) -> ClassLabel:
    return ClassLabel(key=key, name=name, severity=severity, is_normal=normal)


def _yes_no(yes: str = "Yes", no: str = "No") -> list[FieldOption]:
    return [FieldOption(value=0, label=no), FieldOption(value=1, label=yes)]


S = Severity

BRAIN = DiseaseSpec(
    id="brain-tumor",
    name="Brain tumour",
    organ="Brain",
    height=0.035,
    modality=Modality.STACK,
    description="Marks suspected tumour on each slice of a brain MRI and follows it through the scan.",
    image_hint="FLAIR brain MRI: a video, a ZIP of slices, a multi-page TIFF, or several PNG or JPG slices.",
    finding="Suspected tumour",
    classes=[_c("no_tumor", "No tumour marked", S.NONE, normal=True), _c("tumor", "Suspected tumour", S.HIGH)],
)

HEART = DiseaseSpec(
    id="heart-disease",
    name="Coronary heart disease",
    organ="Heart",
    height=0.27,
    modality=Modality.TABULAR,
    description="Estimates coronary heart disease risk from cardiology work-up measurements.",
    classes=[_c("healthy", "No Heart Disease", S.NONE, normal=True), _c("disease", "Heart Disease", S.HIGH)],
    features=[
        FeatureField(name="age", label="Age", group="Demographics", unit="years", min=1, max=120, default=54),
        FeatureField(
            name="sex",
            label="Sex",
            group="Demographics",
            default=1,
            options=[FieldOption(value=0, label="Female"), FieldOption(value=1, label="Male")],
        ),
        FeatureField(
            name="cp",
            label="Chest pain type",
            group="Symptoms",
            default=0,
            options=[
                FieldOption(value=0, label="Typical angina"),
                FieldOption(value=1, label="Atypical angina"),
                FieldOption(value=2, label="Non-anginal pain"),
                FieldOption(value=3, label="Asymptomatic"),
            ],
        ),
        FeatureField(name="exang", label="Exercise-induced angina", group="Symptoms", default=0, options=_yes_no()),
        FeatureField(name="trestbps", label="Resting blood pressure", group="Vitals", unit="mmHg", min=60, max=250, default=130),
        FeatureField(name="thalach", label="Max heart rate achieved", group="Vitals", unit="bpm", min=50, max=230, default=150),
        FeatureField(name="chol", label="Serum cholesterol", group="Labs", unit="mg/dL", min=80, max=700, default=240),
        FeatureField(name="fbs", label="Fasting blood sugar > 120 mg/dL", group="Labs", default=0, options=_yes_no()),
        FeatureField(
            name="restecg",
            label="Resting ECG",
            group="ECG & stress test",
            default=0,
            options=[
                FieldOption(value=0, label="Normal"),
                FieldOption(value=1, label="ST-T wave abnormality"),
                FieldOption(value=2, label="Left ventricular hypertrophy"),
            ],
        ),
        FeatureField(
            name="oldpeak",
            label="ST depression (oldpeak)",
            group="ECG & stress test",
            unit="mm",
            min=0,
            max=10,
            step=0.1,
            default=1.0,
            help="ST depression induced by exercise relative to rest.",
        ),
        FeatureField(
            name="slope",
            label="Peak exercise ST slope",
            group="ECG & stress test",
            default=1,
            options=[
                FieldOption(value=0, label="Upsloping"),
                FieldOption(value=1, label="Flat"),
                FieldOption(value=2, label="Downsloping"),
            ],
        ),
        FeatureField(name="ca", label="Major vessels coloured by fluoroscopy", group="Imaging", min=0, max=4, default=0),
        FeatureField(
            name="thal",
            label="Thallium heart scan",
            group="Imaging",
            default=2,
            options=[
                FieldOption(value=0, label="Unknown"),
                FieldOption(value=1, label="Fixed defect"),
                FieldOption(value=2, label="Normal"),
                FieldOption(value=3, label="Reversible defect"),
            ],
        ),
    ],
)

DIABETES = DiseaseSpec(
    id="diabetes",
    name="Diabetes",
    organ="Pancreas",
    height=0.395,
    modality=Modality.TABULAR,
    description="Predicts type 2 diabetes from routine metabolic measurements.",
    classes=[_c("healthy", "No Diabetes", S.NONE, normal=True), _c("diabetic", "Diabetes", S.MODERATE)],
    features=[
        FeatureField(name="pregnancies", label="Pregnancies", group="History", min=0, max=20, default=1),
        FeatureField(name="Age", label="Age", group="History", unit="years", min=1, max=120, default=33),
        FeatureField(
            name="DiabetesPedigreeFunction",
            label="Diabetes pedigree function",
            group="History",
            min=0,
            max=3,
            step=0.001,
            default=0.47,
            help="Score summarising family history of diabetes.",
        ),
        FeatureField(name="Glucose", label="Plasma glucose (2h OGTT)", group="Labs", unit="mg/dL", min=0, max=300, default=120),
        FeatureField(name="insulin", label="2-hour serum insulin", group="Labs", unit="µU/mL", min=0, max=900, default=80),
        FeatureField(name="BloodPressure", label="Diastolic blood pressure", group="Body", unit="mmHg", min=0, max=150, default=72),
        FeatureField(name="skin_thickness", label="Triceps skin fold", group="Body", unit="mm", min=0, max=100, default=23),
        FeatureField(name="BMI", label="BMI", group="Body", unit="kg/m²", min=0, max=80, step=0.1, default=32.0),
    ],
)


def _cell(name: str, label: str, group: str, default: float, maximum: float, step: float) -> FeatureField:
    return FeatureField(name=name, label=label, group=group, min=0, max=maximum, step=step, default=default)


BREAST = DiseaseSpec(
    id="breast-cancer",
    name="Breast cancer cells",
    organ="Breast",
    height=0.285,
    modality=Modality.TABULAR,
    description="Classifies breast masses as benign or malignant from fine-needle aspirate cell nuclei features.",
    classes=[_c("benign", "Benign", S.LOW, normal=True), _c("malignant", "Malignant", S.HIGH)],
    features=[
        _cell("texture_mean", "Texture", "Mean", 19.29, 60, 0.01),
        _cell("smoothness_mean", "Smoothness", "Mean", 0.096, 0.3, 0.001),
        _cell("compactness_mean", "Compactness", "Mean", 0.104, 0.6, 0.001),
        _cell("concave_points_mean", "Concave points", "Mean", 0.049, 0.4, 0.001),
        _cell("symmetry_mean", "Symmetry", "Mean", 0.181, 0.5, 0.001),
        _cell("fractal_dimension_mean", "Fractal dimension", "Mean", 0.063, 0.2, 0.0001),
        _cell("texture_se", "Texture", "Standard error", 1.22, 8, 0.01),
        _cell("area_se", "Area", "Standard error", 40.3, 1000, 0.1),
        _cell("smoothness_se", "Smoothness", "Standard error", 0.007, 0.06, 0.0001),
        _cell("compactness_se", "Compactness", "Standard error", 0.025, 0.3, 0.0001),
        _cell("concavity_se", "Concavity", "Standard error", 0.032, 0.8, 0.0001),
        _cell("concave_points_se", "Concave points", "Standard error", 0.0118, 0.1, 0.0001),
        _cell("symmetry_se", "Symmetry", "Standard error", 0.0205, 0.15, 0.0001),
        _cell("fractal_dimension_se", "Fractal dimension", "Standard error", 0.0038, 0.06, 0.0001),
        _cell("texture_worst", "Texture", "Worst", 25.7, 80, 0.01),
        _cell("area_worst", "Area", "Worst", 880.6, 8000, 0.1),
        _cell("smoothness_worst", "Smoothness", "Worst", 0.132, 0.4, 0.001),
        _cell("compactness_worst", "Compactness", "Worst", 0.254, 2, 0.001),
        _cell("concavity_worst", "Concavity", "Worst", 0.272, 2.5, 0.001),
        _cell("concave_points_worst", "Concave points", "Worst", 0.115, 0.6, 0.001),
        _cell("symmetry_worst", "Symmetry", "Worst", 0.29, 1.2, 0.001),
        _cell("fractal_dimension_worst", "Fractal dimension", "Worst", 0.084, 0.4, 0.0001),
    ],
)

LIVER = DiseaseSpec(
    id="liver-disease",
    name="Liver disease",
    organ="Liver",
    height=0.36,
    modality=Modality.TABULAR,
    description="Flags likely liver disease from a liver function test panel.",
    classes=[_c("healthy", "No Liver Disease", S.NONE, normal=True), _c("disease", "Liver Disease", S.MODERATE)],
    features=[
        FeatureField(name="Age", label="Age", group="Demographics", unit="years", min=1, max=120, default=45),
        FeatureField(
            name="Gender",
            label="Sex",
            group="Demographics",
            default=0,
            options=[FieldOption(value=0, label="Male"), FieldOption(value=1, label="Female")],
        ),
        FeatureField(
            name="Total_Bilirubin", label="Total bilirubin", group="Bilirubin", unit="mg/dL", min=0, max=80, step=0.1, default=1.0
        ),
        FeatureField(
            name="Direct_Bilirubin",
            label="Direct bilirubin",
            group="Bilirubin",
            unit="mg/dL",
            min=0,
            max=25,
            step=0.1,
            default=0.3,
        ),
        FeatureField(
            name="Alkaline_Phosphotase",
            label="Alkaline phosphatase (ALP)",
            group="Enzymes",
            unit="IU/L",
            min=0,
            max=3000,
            default=200,
        ),
        FeatureField(name="Alamine_Aminotransferase", label="ALT (SGPT)", group="Enzymes", unit="IU/L", min=0, max=3000, default=35),
        FeatureField(name="Aspartate_Aminotransferase", label="AST (SGOT)", group="Enzymes", unit="IU/L", min=0, max=5000, default=40),
        FeatureField(
            name="Total_Protiens", label="Total proteins", group="Proteins", unit="g/dL", min=0, max=12, step=0.1, default=6.5
        ),
        FeatureField(name="Albumin", label="Albumin", group="Proteins", unit="g/dL", min=0, max=7, step=0.1, default=3.2),
        FeatureField(
            name="Albumin_and_Globulin_Ratio",
            label="Albumin / globulin ratio",
            group="Proteins",
            min=0,
            max=4,
            step=0.01,
            default=0.95,
        ),
    ],
)

PARKINSONS = DiseaseSpec(
    id="parkinsons",
    name="Parkinson's disease",
    organ="Nervous system",
    height=0.05,
    modality=Modality.TABULAR,
    description="Screens for Parkinson's disease from sustained-phonation voice measurements.",
    classes=[_c("healthy", "No Parkinson's", S.NONE, normal=True), _c("parkinsons", "Parkinson's Disease", S.MODERATE)],
    features=[
        FeatureField(
            name="MDVPFO",
            label="Average vocal frequency (Fo)",
            group="Pitch",
            unit="Hz",
            min=50,
            max=300,
            step=0.001,
            default=154.2,
        ),
        FeatureField(
            name="MDVPFHI",
            label="Maximum vocal frequency (Fhi)",
            group="Pitch",
            unit="Hz",
            min=50,
            max=650,
            step=0.001,
            default=197.1,
        ),
        FeatureField(
            name="MDVPFLO",
            label="Minimum vocal frequency (Flo)",
            group="Pitch",
            unit="Hz",
            min=50,
            max=300,
            step=0.001,
            default=116.3,
        ),
        FeatureField(name="MDVPJ", label="Jitter", group="Variation", unit="%", min=0, max=0.1, step=0.00001, default=0.0062),
        FeatureField(name="spread2", label="Spread 2", group="Variation", min=0, max=1, step=0.0001, default=0.2266),
        FeatureField(
            name="RPDE",
            label="RPDE",
            group="Nonlinear dynamics",
            min=0,
            max=1,
            step=0.0001,
            default=0.4985,
            help="Recurrence period density entropy.",
        ),
        FeatureField(
            name="DFA",
            label="DFA",
            group="Nonlinear dynamics",
            min=0,
            max=1,
            step=0.0001,
            default=0.7181,
            help="Detrended fluctuation analysis exponent.",
        ),
        FeatureField(
            name="D2", label="Correlation dimension (D2)", group="Nonlinear dynamics", min=0, max=5, step=0.0001, default=2.3818
        ),
    ],
)

DEFINITIONS: list[DiseaseSpec] = [BRAIN, PARKINSONS, HEART, BREAST, LIVER, DIABETES]


def _p(id: str, name: str, organ: str, height: float, modality: Modality, source: str) -> PlannedDisease:
    return PlannedDisease(id=id, name=name, organ=organ, height=height, modality=modality, source=source)


STACK, IMAGE, VALUES = Modality.STACK, Modality.IMAGE, Modality.TABULAR

# Datasets located but not yet checked or trained on.
PLANNED: list[PlannedDisease] = [
    _p("hair-loss", "Hair loss", "Scalp", 0.0, IMAGE, "Norwood-scale photos"),
    _p("brain-bleed", "Brain bleed", "Brain", 0.03, STACK, "Head CT series"),
    _p("multiple-sclerosis", "Multiple sclerosis", "Brain", 0.04, STACK, "MS lesion MRI"),
    _p("stroke-risk", "Stroke risk", "Brain", 0.045, VALUES, "Stroke Prediction Dataset"),
    _p("epilepsy", "Epilepsy", "Brain", 0.05, VALUES, "EEG recordings"),
    _p("autism", "Autism screening", "Brain", 0.055, VALUES, "UCI Autism Screening Adult"),
    _p("retina", "Eye disease", "Eyes", 0.065, IMAGE, "Retinal photographs"),
    _p("anaemia", "Anaemia", "Eyes", 0.07, IMAGE, "Eyes Defy Anemia"),
    _p("ear-infection", "Ear infection", "Ears", 0.075, IMAGE, "Eardrum photos"),
    _p("dental", "Dental disease", "Teeth", 0.1, IMAGE, "Dental X-rays"),
    _p("sore-throat", "Sore throat", "Throat", 0.125, IMAGE, "Pharyngitis photos"),
    _p("thyroid-nodule", "Thyroid nodule", "Thyroid", 0.155, IMAGE, "TN5000 ultrasound"),
    _p("thyroid-function", "Thyroid function", "Thyroid", 0.16, VALUES, "UCI Thyroid Disease"),
    _p("lung-nodule", "Lung nodule", "Lungs", 0.235, STACK, "LUNA16 CT"),
    _p("covid-ct", "COVID-19", "Lungs", 0.245, STACK, "COVID-19 CT scans"),
    _p("pneumonia", "Pneumonia", "Lungs", 0.25, IMAGE, "Chest X-ray Pneumonia"),
    _p("tuberculosis", "Tuberculosis", "Lungs", 0.255, IMAGE, "TB Chest X-ray"),
    _p("heart-failure", "Heart failure", "Heart", 0.265, STACK, "EchoNet-Dynamic video"),
    _p("arrhythmia", "Heart rhythm", "Heart", 0.275, VALUES, "MIT-BIH ECG"),
    _p("breast-lump", "Breast lump", "Breast", 0.29, IMAGE, "BUSI ultrasound"),
    _p("liver-tumour", "Liver tumour", "Liver", 0.355, STACK, "LiTS CT"),
    _p("hepatitis-c", "Hepatitis C", "Liver", 0.365, VALUES, "UCI HCV data"),
    _p("pancreas-tumour", "Pancreas tumour", "Pancreas", 0.39, STACK, "Pancreas CT"),
    _p("kidney-tumour", "Kidney tumour", "Kidneys", 0.405, STACK, "KiTS19 CT"),
    _p("kidney-stone", "Kidney stone and cyst", "Kidneys", 0.41, IMAGE, "CT Kidney Dataset"),
    _p("kidney-disease", "Chronic kidney disease", "Kidneys", 0.415, VALUES, "UCI Chronic Kidney Disease"),
    _p("spine", "Spine conditions", "Spine", 0.425, VALUES, "UCI Vertebral Column"),
    _p("bowel-polyp", "Bowel polyp", "Bowel", 0.445, STACK, "Kvasir-SEG endoscopy"),
    _p("appendicitis", "Appendicitis", "Appendix", 0.46, VALUES, "Regensburg Appendicitis"),
    _p("pcos", "Polycystic ovaries", "Ovaries", 0.475, IMAGE, "PCOS ultrasound"),
    _p("fetal-health", "Fetal health", "Womb", 0.48, VALUES, "UCI Cardiotocography"),
    _p("maternal-risk", "Pregnancy risk", "Womb", 0.485, VALUES, "UCI Maternal Health Risk"),
    _p("cervical", "Cervical cancer", "Cervix", 0.495, IMAGE, "SIPaKMeD cells"),
    _p("prostate", "Prostate cancer", "Prostate", 0.5, IMAGE, "PANDA biopsies"),
    _p("malaria", "Malaria", "Blood", 0.56, IMAGE, "NIH malaria cells"),
    _p("leukaemia", "Leukaemia", "Blood", 0.57, IMAGE, "Leukemia cell images"),
    _p("sickle-cell", "Sickle cell", "Blood", 0.58, IMAGE, "Sickle cell smears"),
    _p("sepsis", "Sepsis", "Blood", 0.59, VALUES, "PhysioNet sepsis"),
    _p("skin", "Skin cancer and rashes", "Skin", 0.64, IMAGE, "HAM10000, DermNet"),
    _p("mpox", "Mpox", "Skin", 0.65, IMAGE, "Monkeypox Skin Lesion"),
    _p("knee-arthritis", "Knee arthritis", "Knees", 0.735, IMAGE, "Knee X-ray severity"),
    _p("fracture", "Bone fracture", "Bones", 0.82, IMAGE, "Multi-region fracture X-ray"),
    _p("foot-ulcer", "Diabetic foot ulcer", "Feet", 0.965, IMAGE, "Foot ulcer photos"),
    _p("nails", "Nail disease", "Nails", 0.99, IMAGE, "Nail disease photos"),
]
