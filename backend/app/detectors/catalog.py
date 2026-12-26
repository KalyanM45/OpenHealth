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

BLEED = DiseaseSpec(
    id="brain-bleed",
    name="Brain bleed",
    organ="Brain",
    height=0.03,
    modality=Modality.STACK,
    description="Marks suspected bleeding on each slice of a head CT and follows it through the scan.",
    image_hint="Head CT, brain view: a video, a ZIP of slices, a multi-page TIFF, or several PNG or JPG slices.",
    finding="Suspected bleeding",
    classes=[_c("no_bleed", "No bleeding marked", S.NONE, normal=True), _c("bleed", "Suspected bleeding", S.CRITICAL)],
)

MS = DiseaseSpec(
    id="multiple-sclerosis",
    name="Multiple sclerosis",
    organ="Brain",
    height=0.04,
    modality=Modality.STACK,
    description="Marks bright spots that look like multiple sclerosis on each slice of a brain MRI.",
    image_hint="Brain MRI, FLAIR sequence: a video, a ZIP of slices, a multi-page TIFF, or several PNG or JPG slices.",
    finding="Suspected spot",
    classes=[_c("no_spot", "No spots marked", S.NONE, normal=True), _c("spot", "Suspected spot", S.MODERATE)],
)

COVID = DiseaseSpec(
    id="covid-ct",
    name="COVID-19 changes",
    organ="Lungs",
    height=0.245,
    modality=Modality.STACK,
    description="Marks hazy areas like those of COVID-19 on each slice of a chest CT and follows them through the scan.",
    image_hint="Chest CT, lung view: a video, a ZIP of slices, a multi-page TIFF, or several PNG or JPG slices.",
    finding="Hazy area",
    classes=[_c("no_change", "No hazy areas marked", S.NONE, normal=True), _c("change", "Hazy area", S.HIGH)],
)

LIVER_TUMOUR = DiseaseSpec(
    id="liver-tumour",
    name="Liver tumour",
    organ="Liver",
    height=0.355,
    modality=Modality.STACK,
    description="Marks suspected tumours in the liver on each slice of a CT and follows them through the scan.",
    image_hint="Abdominal CT with contrast: a video, a ZIP of slices, a multi-page TIFF, or several PNG or JPG slices.",
    finding="Suspected tumour",
    classes=[_c("no_tumour", "No tumour marked", S.NONE, normal=True), _c("tumour", "Suspected tumour", S.HIGH)],
)

KIDNEY_TUMOUR = DiseaseSpec(
    id="kidney-tumour",
    name="Kidney tumour",
    organ="Kidneys",
    height=0.405,
    modality=Modality.STACK,
    description="Marks suspected kidney tumours on each slice of a CT and follows them through the scan.",
    image_hint="Abdominal CT with contrast: a video, a ZIP of slices, a multi-page TIFF, or several PNG or JPG slices.",
    finding="Suspected tumour",
    classes=[_c("no_tumour", "No tumour marked", S.NONE, normal=True), _c("tumour", "Suspected tumour", S.HIGH)],
)

BOWEL = DiseaseSpec(
    id="bowel-polyp",
    name="Bowel polyp",
    organ="Bowel",
    height=0.445,
    modality=Modality.STACK,
    description="Marks polyps in colonoscopy footage and follows each one from frame to frame.",
    image_hint="Colonoscopy: a video, or one or more PNG or JPG frames.",
    unit="frame",
    color=True,
    finding="Suspected polyp",
    classes=[_c("no_polyp", "No polyp marked", S.NONE, normal=True), _c("polyp", "Suspected polyp", S.MODERATE)],
)

BREAST_LUMP = DiseaseSpec(
    id="breast-lump",
    name="Breast lump",
    organ="Breast",
    height=0.29,
    modality=Modality.IMAGE,
    description="Marks lumps on a breast ultrasound and says whether each looks more like a harmless or a cancerous one.",
    image_hint="Breast ultrasound: one PNG, JPG or TIFF image.",
    unit="image",
    finding="Lump",
    classes=[
        _c("no_lump", "No lump marked", S.NONE, normal=True),
        _c("benign", "looks harmless", S.MODERATE),
        _c("malignant", "looks suspicious", S.HIGH),
    ],
)

PNEUMONIA = DiseaseSpec(
    id="pneumonia",
    name="Pneumonia",
    organ="Lungs",
    height=0.25,
    modality=Modality.IMAGE,
    description="Checks a child's chest X-ray for pneumonia and says whether it looks more like a viral or a bacterial one.",
    image_hint="Chest X-ray of a child, from the front: one PNG or JPG image.",
    unit="image",
    classes=[
        _c("normal", "Clear lungs", S.NONE, normal=True),
        _c("virus", "Looks like viral pneumonia", S.HIGH),
        _c("bacteria", "Looks like bacterial pneumonia", S.HIGH),
    ],
)

MALARIA = DiseaseSpec(
    id="malaria",
    name="Malaria",
    organ="Blood",
    height=0.56,
    modality=Modality.IMAGE,
    description="Looks for a malaria parasite inside one red blood cell.",
    image_hint="One stained red blood cell, cut out of a thin blood smear: a PNG or JPG image.",
    unit="image",
    color=True,
    classes=[_c("clear", "No parasite found", S.NONE, normal=True), _c("parasite", "Looks like a malaria parasite", S.HIGH)],
)

SKIN = DiseaseSpec(
    id="skin",
    name="Skin cancer",
    organ="Skin",
    height=0.64,
    modality=Modality.IMAGE,
    description="Compares a skin spot with seven common kinds, three of which are cancer or can turn into it.",
    image_hint="One skin spot, photographed through a dermatoscope: a PNG or JPG image.",
    unit="image",
    color=True,
    classes=[
        _c("harmless", "Looks harmless", S.NONE, normal=True),
        _c("akiec", "Looks like actinic keratosis or Bowen's disease", S.MODERATE),
        _c("bcc", "Looks like basal cell carcinoma", S.HIGH),
        _c("mel", "Looks like melanoma", S.CRITICAL),
    ],
)

KNEE = DiseaseSpec(
    id="knee-arthritis",
    name="Knee arthritis",
    organ="Knees",
    height=0.735,
    modality=Modality.IMAGE,
    description="Grades arthritis on a knee X-ray, from none to severe.",
    image_hint="X-ray of one knee, taken standing, from the front: one PNG or JPG image.",
    unit="image",
    classes=[
        _c("none", "No clear arthritis", S.NONE, normal=True),
        _c("grade_2", "Looks like mild arthritis", S.LOW),
        _c("grade_3", "Looks like moderate arthritis", S.MODERATE),
        _c("grade_4", "Looks like severe arthritis", S.HIGH),
    ],
)

HEART = DiseaseSpec(
    id="heart-disease",
    name="Coronary heart disease",
    organ="Heart",
    height=0.27,
    modality=Modality.TABULAR,
    description="Estimates coronary heart disease risk from cardiology work-up measurements.",
    image_hint="You need the results of an exercise test and a heart scan, as well as blood pressure and cholesterol.",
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
        FeatureField(
            name="exang",
            label="Exercise-induced angina",
            group="Symptoms",
            help="Chest pain that came on during the exercise test.",
            default=0,
            options=_yes_no(),
        ),
        FeatureField(name="trestbps", label="Resting blood pressure", group="Vitals", unit="mmHg", min=60, max=250, default=130),
        FeatureField(
            name="thalach",
            label="Max heart rate achieved",
            group="Vitals",
            help="The highest pulse reached in the exercise test.",
            unit="bpm",
            min=50,
            max=230,
            default=150,
        ),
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
            help="How far one part of the heart trace drops during exercise. It is in the exercise test report.",
        ),
        FeatureField(
            name="slope",
            label="Peak exercise ST slope",
            help="The direction of the heart trace at the hardest point of the exercise test. It is in the same report.",
            group="ECG & stress test",
            default=1,
            options=[
                FieldOption(value=0, label="Upsloping"),
                FieldOption(value=1, label="Flat"),
                FieldOption(value=2, label="Downsloping"),
            ],
        ),
        FeatureField(
            name="ca",
            label="Major vessels coloured by fluoroscopy",
            group="Imaging",
            help="How many large heart arteries showed up in an X-ray film with dye. See the angiogram report.",
            min=0,
            max=4,
            default=0,
        ),
        FeatureField(
            name="thal",
            label="Thallium heart scan",
            help="A scan that shows how well blood reaches the heart muscle. Choose Unknown if you did not have one.",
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
        FeatureField(name="Glucose", label="Plasma glucose (2h OGTT)", group="Labs", unit="mg/dL", min=30, max=300, default=120),
        FeatureField(name="insulin", label="2-hour serum insulin", group="Labs", unit="µU/mL", min=1, max=900, default=80),
        FeatureField(name="BloodPressure", label="Diastolic blood pressure", group="Body", unit="mmHg", min=20, max=150, default=72),
        FeatureField(name="skin_thickness", label="Triceps skin fold", group="Body", unit="mm", min=3, max=100, default=23),
        FeatureField(name="BMI", label="BMI", group="Body", unit="kg/m²", min=10, max=80, step=0.1, default=32.0),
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


def _num(
    name: str, label: str, group: str, unit: str | None, low: float, high: float, step: float, default: float, help: str | None = None
) -> FeatureField:
    return FeatureField(name=name, label=label, group=group, unit=unit, min=low, max=high, step=step, default=default, help=help)


_SEX = [FieldOption(value=0, label="Female"), FieldOption(value=1, label="Male")]

SPINE = DiseaseSpec(
    id="spine",
    name="Spine conditions",
    organ="Spine",
    height=0.425,
    modality=Modality.TABULAR,
    description="Checks the angles of the lower back and pelvis, measured on an X-ray, for a slipped disc or vertebra.",
    classes=[_c("normal", "Usual shape", S.NONE, normal=True), _c("abnormal", "Unusual shape", S.MODERATE)],
    features=[
        _num("pelvic_incidence", "Pelvic incidence", "Pelvis", "°", 10, 150, 0.1, 51.7),
        _num("pelvic_tilt", "Pelvic tilt", "Pelvis", "°", -20, 60, 0.1, 12.8),
        _num("sacral_slope", "Sacral slope", "Pelvis", "°", 0, 130, 0.1, 38.9),
        _num("pelvic_radius", "Pelvic radius", "Pelvis", "mm", 60, 180, 0.1, 123.9),
        _num("lumbar_lordosis", "Lumbar lordosis", "Lower back", "°", 5, 140, 0.1, 43.5),
        _num("slip", "Slip of the lowest vertebra", "Lower back", "mm", -20, 450, 0.1, 2.2),
    ],
)

HEPATITIS_C = DiseaseSpec(
    id="hepatitis-c",
    name="Hepatitis C",
    organ="Liver",
    height=0.365,
    modality=Modality.TABULAR,
    description="Looks for signs of hepatitis C liver damage in routine blood tests.",
    classes=[_c("healthy", "No signs", S.NONE, normal=True), _c("hepatitis_c", "Signs of hepatitis C", S.HIGH)],
    features=[
        _num("Age", "Age", "About you", "years", 1, 120, 1, 47),
        FeatureField(name="Sex", label="Sex", group="About you", default=1, options=_SEX),
        _num("ALT", "ALT", "Liver enzymes", "U/L", 0, 2000, 0.1, 23),
        _num("AST", "AST", "Liver enzymes", "U/L", 0, 2000, 0.1, 25),
        _num("ALP", "Alkaline phosphatase", "Liver enzymes", "U/L", 0, 1500, 0.1, 66),
        _num("GGT", "GGT", "Liver enzymes", "U/L", 0, 2000, 0.1, 22),
        _num("CHE", "Cholinesterase", "Liver enzymes", "kU/L", 0.5, 25, 0.01, 8.3),
        _num("ALB", "Albumin", "Other blood tests", "g/L", 5, 90, 0.1, 42),
        _num("PROT", "Total protein", "Other blood tests", "g/L", 20, 120, 0.1, 72),
        _num("BIL", "Bilirubin", "Other blood tests", "µmol/L", 0, 600, 0.1, 7),
        _num("CHOL", "Cholesterol", "Other blood tests", "mmol/L", 0.5, 20, 0.01, 5.3),
        _num("CREA", "Creatinine", "Other blood tests", "µmol/L", 5, 2000, 1, 77),
    ],
)

THYROID = DiseaseSpec(
    id="thyroid-function",
    name="Underactive thyroid",
    organ="Thyroid",
    height=0.16,
    modality=Modality.TABULAR,
    description="Looks for an underactive thyroid in hormone tests.",
    classes=[_c("normal", "No signs", S.NONE, normal=True), _c("hypothyroid", "Signs of an underactive thyroid", S.MODERATE)],
    features=[
        _num("age", "Age", "About you", "years", 0, 120, 1, 54),
        FeatureField(name="sex", label="Sex", group="About you", default=0, options=_SEX),
        FeatureField(name="pregnant", label="Pregnant", group="About you", default=0, options=_yes_no()),
        FeatureField(name="on_thyroxine", label="Takes thyroxine", group="About you", default=0, options=_yes_no()),
        FeatureField(name="thyroid_surgery", label="Had thyroid surgery", group="About you", default=0, options=_yes_no()),
        _num("TSH", "TSH", "Hormones", "mU/L", 0, 600, 0.001, 1.4),
        _num("T3", "Total T3", "Hormones", "nmol/L", 0, 20, 0.01, 2),
        _num("TT4", "Total T4", "Hormones", "nmol/L", 1, 500, 1, 104),
        _num("T4U", "T4 uptake", "Hormones", None, 0.1, 3, 0.01, 0.98),
        _num("FTI", "Free T4 index", "Hormones", None, 1, 500, 1, 108),
    ],
)


def _pick(name: str, label: str, group: str, options: list[FieldOption], help: str | None = None) -> FeatureField:
    return FeatureField(name=name, label=label, group=group, default=0, options=options, help=help)


_STRIP = [FieldOption(value=i, label=t) for i, t in enumerate(("None", "+", "++", "+++"))]

PARKINSONS = DiseaseSpec(
    id="parkinsons",
    name="Parkinson's disease",
    organ="Nervous system",
    height=0.05,
    modality=Modality.TABULAR,
    description="Looks for signs of Parkinson's disease in measurements of a held 'aah'.",
    image_hint="You need the results of a voice analysis: someone says 'aah' for five seconds and a program measures it.",
    classes=[_c("healthy", "No signs", S.NONE, normal=True), _c("parkinsons", "Signs of Parkinson's disease", S.MODERATE)],
    features=[
        FeatureField(
            name="Gender",
            label="Sex",
            group="About you",
            default=0,
            options=[
                FieldOption(value=1, label="Female"),
                FieldOption(value=0, label="Male"),
            ],
        ),
        _num(
            "Jitter_rel",
            "Jitter",
            "Steadiness",
            "%",
            0,
            15,
            0.01,
            0.48,
            "How much the pitch shakes from one beat of the voice to the next.",
        ),
        _num("Shim_loc", "Shimmer", "Steadiness", None, 0, 1, 0.001, 0.033, "How much the loudness shakes from one beat to the next."),
        _num("PPE", "Pitch period entropy", "Steadiness", None, 0, 1, 0.001, 0.24, "How unpredictable the changes in pitch are."),
        _num(
            "HNR35",
            "Harmonics-to-noise ratio, 0 to 3500 Hz",
            "Clearness",
            None,
            0,
            200,
            0.1,
            90,
            "How much of the sound is voice rather than breath.",
        ),
        _num(
            "GNE", "Glottal-to-noise ratio", "Clearness", None, 0, 1, 0.001, 0.93, "How much of the sound comes from the vocal cords."
        ),
        _num(
            "RPDE",
            "Recurrence period density entropy",
            "Clearness",
            None,
            0,
            1,
            0.001,
            0.31,
            "How far the voice is from a perfectly regular tone.",
        ),
        _num("DFA", "Detrended fluctuation analysis", "Clearness", None, 0, 1.5, 0.001, 0.61, "What kind of noise is in the voice."),
    ],
)

KIDNEY = DiseaseSpec(
    id="kidney-disease",
    name="Chronic kidney disease",
    organ="Kidneys",
    height=0.415,
    modality=Modality.TABULAR,
    description="Looks for signs of long-term kidney disease in blood and urine tests.",
    image_hint="You need a blood test and a urine test.",
    classes=[_c("healthy", "No signs", S.NONE, normal=True), _c("ckd", "Signs of chronic kidney disease", S.HIGH)],
    features=[
        _num("age", "Age", "About you", "years", 1, 120, 1, 46),
        _num("bp", "Diastolic blood pressure", "About you", "mmHg", 30, 200, 1, 71, "The lower of the two numbers."),
        _pick("htn", "High blood pressure", "About you", _yes_no()),
        _pick("dm", "Diabetes", "About you", _yes_no()),
        _pick("cad", "Coronary heart disease", "About you", _yes_no()),
        _pick("appet", "Poor appetite", "About you", _yes_no()),
        _pick("pe", "Swollen feet or ankles", "About you", _yes_no()),
        _num("sg", "Specific gravity", "Urine test", None, 1, 1.04, 0.005, 1.02, "How concentrated the urine is."),
        _pick(
            "al",
            "Albumin",
            "Urine test",
            [FieldOption(value=i, label=str(i)) for i in range(6)],
            "Protein in the urine, from 0 (none) to 5.",
        ),
        _pick(
            "su",
            "Sugar",
            "Urine test",
            [FieldOption(value=i, label=str(i)) for i in range(6)],
            "Sugar in the urine, from 0 (none) to 5.",
        ),
        _num("sc", "Creatinine", "Blood test", "mg/dL", 0.1, 100, 0.1, 0.9),
        _num("bu", "Urea", "Blood test", "mg/dL", 1, 500, 1, 33),
        _num("hemo", "Haemoglobin", "Blood test", "g/dL", 2, 25, 0.1, 15),
        _num("bgr", "Blood sugar, at any time", "Blood test", "mg/dL", 20, 700, 1, 108),
        _num("sod", "Sodium", "Blood test", "mmol/L", 90, 180, 1, 141),
        _num("pot", "Potassium", "Blood test", "mmol/L", 1.5, 10, 0.1, 4.3),
        _num("wbcc", "White blood cells", "Blood test", "per µL", 1000, 60000, 100, 7700),
    ],
)

STROKE = DiseaseSpec(
    id="stroke-risk",
    name="Stroke risk",
    organ="Brain",
    height=0.045,
    modality=Modality.TABULAR,
    description="Compares an adult with people who have had a stroke. Age counts most.",
    classes=[_c("lower", "Fewer signs of risk", S.NONE, normal=True), _c("raised", "Raised risk of stroke", S.HIGH)],
    features=[
        _num("age", "Age", "About you", "years", 18, 120, 1, 50),
        FeatureField(name="sex", label="Sex", group="About you", default=0, options=_SEX),
        _num(
            "bmi", "Body mass index", "About you", "kg/m²", 10, 100, 0.1, 27, "Weight in kilograms divided by height in metres, twice."
        ),
        _pick(
            "smoking",
            "Smoking",
            "About you",
            [
                FieldOption(value=0, label="Never"),
                FieldOption(value=1, label="In the past"),
                FieldOption(value=2, label="Now"),
            ],
        ),
        _pick("hypertension", "High blood pressure", "Health", _yes_no()),
        _pick("heart_disease", "Heart disease", "Health", _yes_no()),
        _num("glucose", "Average blood sugar", "Health", "mg/dL", 40, 400, 1, 92),
    ],
)

APPENDICITIS = DiseaseSpec(
    id="appendicitis",
    name="Appendicitis in children",
    organ="Appendix",
    height=0.46,
    modality=Modality.TABULAR,
    description="Looks for signs of appendicitis in a child with tummy pain, before an ultrasound.",
    image_hint="You need the results of a doctor's examination and a blood and urine test.",
    classes=[_c("other", "Fewer signs", S.NONE, normal=True), _c("appendicitis", "Signs of appendicitis", S.HIGH)],
    features=[
        _num("Age", "Age", "The child", "years", 0, 18.9, 0.1, 11),
        FeatureField(name="Sex", label="Sex", group="The child", default=0, options=_SEX),
        _num("Body_Temperature", "Temperature", "The child", "°C", 34, 42, 0.1, 37.2),
        _pick("Lower_Right_Abd_Pain", "Pain low on the right", "Symptoms", _yes_no()),
        _pick("Migratory_Pain", "Pain moved there from elsewhere", "Symptoms", _yes_no()),
        _pick("Coughing_Pain", "Coughing hurts", "Symptoms", _yes_no()),
        _pick("Nausea", "Feels or is sick", "Symptoms", _yes_no()),
        _pick("Loss_of_Appetite", "No appetite", "Symptoms", _yes_no()),
        _pick(
            "Contralateral_Rebound_Tenderness",
            "Right side hurts when the left is let go",
            "Examination",
            _yes_no(),
            "The doctor presses on the left of the belly and lets go quickly.",
        ),
        _pick(
            "Peritonitis",
            "Tense belly wall",
            "Examination",
            [
                FieldOption(value=0, label="No"),
                FieldOption(value=1, label="In one place"),
                FieldOption(value=2, label="Everywhere"),
            ],
            "The belly muscles tighten by themselves when touched.",
        ),
        _pick("Psoas_Sign", "Stretching the right leg back hurts", "Examination", _yes_no()),
        _num("WBC_Count", "White blood cells", "Tests", "10⁹/L", 0.5, 60, 0.1, 9.6),
        _num("Neutrophil_Percentage", "Neutrophils", "Tests", "%", 1, 100, 0.1, 62),
        _num("CRP", "CRP", "Tests", "mg/L", 0, 500, 1, 5, "Rises with inflammation."),
        _pick("Ketones_in_Urine", "Ketones in the urine", "Tests", _STRIP),
    ],
)

FETAL = DiseaseSpec(
    id="fetal-health",
    name="Baby's heartbeat before birth",
    organ="Womb",
    height=0.48,
    modality=Modality.TABULAR,
    description="Reads the measurements of a heartbeat recording (CTG) of an unborn baby.",
    image_hint="You need the report of a CTG, the recording of the baby's heartbeat and the contractions.",
    classes=[_c("normal", "Looks normal", S.NONE, normal=True), _c("suspect", "Needs a closer look", S.HIGH)],
    features=[
        _num("LB", "Baseline heart rate", "Heartbeat", "bpm", 50, 220, 1, 132),
        _num("AC", "Accelerations", "Heartbeat", "per 10 min", 0, 30, 0.1, 2, "Short rises in the heart rate. A good sign."),
        _num("DL", "Light decelerations", "Heartbeat", "per 10 min", 0, 30, 0.1, 0, "Short, shallow drops in the heart rate."),
        _num("DP", "Prolonged decelerations", "Heartbeat", "per 10 min", 0, 10, 0.1, 0, "Drops that last longer than two minutes."),
        _num("ASTV", "Time with abnormal short-term variability", "Variability", "%", 0, 100, 1, 41),
        _num("MSTV", "Average short-term variability", "Variability", "ms", 0, 20, 0.1, 1.4),
        _num("ALTV", "Time with abnormal long-term variability", "Variability", "%", 0, 100, 1, 0),
        _num("MLTV", "Average long-term variability", "Variability", "ms", 0, 80, 0.1, 8),
        _num("FM", "Movements", "Baby and womb", "per 10 min", 0, 400, 0.1, 0),
        _num("UC", "Contractions", "Baby and womb", "per 10 min", 0, 20, 0.1, 3),
    ],
)

MATERNAL = DiseaseSpec(
    id="maternal-risk",
    name="Pregnancy risk",
    organ="Womb",
    height=0.485,
    modality=Modality.TABULAR,
    description="Looks for signs of a high-risk pregnancy in six simple measurements.",
    classes=[_c("lower", "Fewer signs of risk", S.NONE, normal=True), _c("high", "Signs of a high-risk pregnancy", S.HIGH)],
    features=[
        _num("Age", "Age", "About you", "years", 10, 70, 1, 25),
        _num("SystolicBP", "Upper blood pressure", "Measurements", "mmHg", 60, 250, 1, 115),
        _num("DiastolicBP", "Lower blood pressure", "Measurements", "mmHg", 30, 160, 1, 75),
        _num("BS", "Blood sugar", "Measurements", "mmol/L", 2, 40, 0.1, 7),
        _num("BodyTemp", "Temperature", "Measurements", "°C", 34, 42, 0.1, 36.7),
        _num("HeartRate", "Resting heart rate", "Measurements", "bpm", 30, 220, 1, 75),
    ],
)

SEPSIS = DiseaseSpec(
    id="sepsis",
    name="Sepsis in intensive care",
    organ="Blood",
    height=0.59,
    modality=Modality.TABULAR,
    description="Looks for the first signs of sepsis in the latest measurements of someone in intensive care.",
    image_hint="You need the monitor and the last blood test of a person in intensive care.",
    classes=[_c("lower", "Fewer signs", S.NONE, normal=True), _c("sepsis", "Early signs of sepsis", S.CRITICAL)],
    features=[
        _num("Age", "Age", "The patient", "years", 14, 120, 1, 62),
        FeatureField(name="Gender", label="Sex", group="The patient", default=0, options=_SEX),
        _num("HR", "Heart rate", "Monitor", "bpm", 10, 300, 1, 84),
        _num("Resp", "Breaths", "Monitor", "per minute", 1, 100, 1, 18),
        _num("Temp", "Temperature", "Monitor", "°C", 20, 50, 0.1, 36.9),
        _num("O2Sat", "Oxygen level", "Monitor", "%", 20, 100, 1, 98),
        _num("SBP", "Upper blood pressure", "Monitor", "mmHg", 20, 300, 1, 121),
        _num("MAP", "Mean blood pressure", "Monitor", "mmHg", 20, 300, 1, 80),
        _num("WBC", "White blood cells", "Blood test", "10⁹/L", 0, 500, 0.1, 10.5),
        _num("Platelets", "Platelets", "Blood test", "10⁹/L", 1, 2500, 1, 190),
        _num("Creatinine", "Creatinine", "Blood test", "mg/dL", 0.1, 50, 0.1, 0.9),
        _num("BUN", "Urea nitrogen", "Blood test", "mg/dL", 1, 300, 1, 18),
        _num("Glucose", "Blood sugar", "Blood test", "mg/dL", 10, 1000, 1, 127),
    ],
)


def _photo(
    id: str, name: str, organ: str, height: float, description: str, hint: str, classes: list[ClassLabel], color: bool = True
) -> DiseaseSpec:
    """A condition judged from one picture, without marking a place on it."""
    return DiseaseSpec(id=id, name=name, organ=organ, height=height, modality=Modality.IMAGE, description=description,
                       image_hint=hint, unit="image", color=color, classes=classes)  # fmt: skip


RETINA = _photo(
    "retina", "Diabetic eye disease", "Eyes", 0.065,
    "Grades the damage that diabetes does to the back of the eye.",
    "A photo of the back of the eye (retina), taken with a fundus camera: a PNG or JPG image.",
    [
        _c("none", "No damage seen", S.NONE, normal=True),
        _c("mild", "Looks like mild damage", S.LOW),
        _c("moderate", "Looks like moderate damage", S.MODERATE),
        _c("severe", "Looks like severe damage", S.HIGH),
        _c("proliferative", "Looks like new, fragile blood vessels", S.CRITICAL),
    ],
)  # fmt: skip

LEUKAEMIA = _photo(
    "leukaemia", "Leukaemia", "Blood", 0.57,
    "Looks at one white blood cell for signs of acute lymphoblastic leukaemia.",
    "One stained white blood cell on a black background, cut out of a bone marrow smear: a PNG, JPG or BMP image.",
    [_c("healthy", "Looks like a healthy cell", S.NONE, normal=True), _c("blast", "Looks like a leukaemia cell", S.CRITICAL)],
)  # fmt: skip

MPOX = _photo(
    "mpox", "Mpox", "Skin", 0.65,
    "Compares a rash with photos of mpox, chickenpox and measles.",
    "A close photo of the rash in good light: a PNG or JPG image.",
    [_c("other", "Looks like another rash", S.NONE, normal=True), _c("mpox", "Looks like mpox", S.HIGH)],
)  # fmt: skip

FOOT_ULCER = _photo(
    "foot-ulcer", "Diabetic foot ulcer", "Feet", 0.965,
    "Tells an open foot wound from healthy skin.",
    "A close photo of one spot on the foot: a PNG or JPG image.",
    [_c("healthy", "Looks like healthy skin", S.NONE, normal=True), _c("ulcer", "Looks like a foot ulcer", S.HIGH)],
)  # fmt: skip

NAILS = _photo(
    "nails", "Nail disease", "Nails", 0.99,
    "Compares a nail with healthy ones and with five diseases.",
    "A close photo of one nail: a PNG or JPG image.",
    [
        _c("healthy", "Looks healthy", S.NONE, normal=True),
        _c("pitting", "Looks like pitting", S.LOW),
        _c("ram_horn", "Looks like a ram's horn nail", S.LOW),
        _c("clubbing", "Looks like clubbing", S.MODERATE),
        _c("blue", "Looks blue", S.HIGH),
        _c("melanoma", "Looks like melanoma under the nail", S.CRITICAL),
    ],
)  # fmt: skip

RHYTHM = DiseaseSpec(
    id="arrhythmia",
    name="Heart rhythm",
    organ="Heart",
    height=0.275,
    modality=Modality.SIGNAL,
    description="Finds every heartbeat in an ECG and marks extra beats.",
    image_hint="One lead of an ECG as CSV or TXT, 10 seconds to 2 minutes: one value per line, or time and value. "
    "Write the rate on the first line, such as 360 Hz.",
    unit="beat",
    rate=360,
    finding="Extra beats",
    classes=[
        _c("usual", "Usual beats", S.NONE, normal=True),
        _c("upper", "Extra beats from the upper heart", S.MODERATE),
        _c("lower", "Extra beats from the lower heart", S.HIGH),
    ],
)

SEIZURE = DiseaseSpec(
    id="epilepsy",
    name="Seizure in a brain recording",
    organ="Brain",
    height=0.05,
    modality=Modality.SIGNAL,
    description="Reads one channel of an EEG second by second and marks the ones that look like a seizure.",
    image_hint="One channel of an EEG in microvolts as CSV or TXT, 10 seconds to 2 minutes: one value per line, or time and value. "
    "Write the rate on the first line, such as 178 Hz.",
    unit="second",
    rate=178,
    finding="Seizure activity",
    classes=[_c("quiet", "No seizure seen", S.NONE, normal=True), _c("seizure", "Looks like a seizure", S.HIGH)],
)

ANAEMIA = _photo(
    "anaemia", "Anaemia", "Eyes", 0.07,
    "Judges the colour of the inner lower eyelid.",
    "Pull the lower eyelid down and take a close photo of its inside in daylight, without flash. Crop it to the red part.",
    [_c("fine", "Looks like enough haemoglobin", S.NONE, normal=True), _c("anaemia", "Looks pale", S.MODERATE)],
)  # fmt: skip

EAR = _photo(
    "ear-infection", "Ear infection", "Ears", 0.075,
    "Looks at the eardrum for an infection of the middle or outer ear.",
    "A photo of the eardrum taken with an otoscope: a PNG, JPG or TIFF image.",
    [
        _c("normal", "No infection seen", S.NONE, normal=True),
        _c("outer", "Looks like an outer ear infection", S.LOW),
        _c("acute", "Looks like a middle ear infection", S.MODERATE),
        _c("chronic", "Looks like a long-lasting middle ear infection", S.HIGH),
    ],
)  # fmt: skip

DENTAL = DiseaseSpec(
    id="dental",
    name="Teeth",
    organ="Teeth",
    height=0.1,
    modality=Modality.IMAGE,
    description="Marks teeth on an X-ray of the whole jaw that look like they need treatment.",
    image_hint="A panoramic dental X-ray (OPG): a PNG or JPG image.",
    unit="image",
    finding="Tooth to check",
    classes=[
        _c("healthy", "No tooth marked", S.NONE, normal=True),
        _c("problem", "A tooth looks like it needs treatment", S.MODERATE),
    ],
)

THROAT = _photo(
    "sore-throat", "Sore throat", "Throat", 0.125,
    "Looks for swelling, redness and coating at the back of the throat.",
    "A bright photo of the back of the open mouth: a PNG or JPG image.",
    [_c("clear", "Looks like a healthy throat", S.NONE, normal=True), _c("sore", "Looks inflamed", S.LOW)],
)  # fmt: skip

NODULE = _photo(
    "thyroid-nodule", "Thyroid nodule", "Thyroid", 0.155,
    "Judges a thyroid nodule on ultrasound.",
    "An ultrasound picture that shows the nodule: a PNG or JPG image.",
    [_c("benign", "Looks harmless", S.NONE, normal=True), _c("malignant", "Looks suspicious", S.HIGH)],
    color=False,
)  # fmt: skip

TUBERCULOSIS = _photo(
    "tuberculosis", "Tuberculosis", "Lungs", 0.255,
    "Looks for signs of tuberculosis on a chest X-ray.",
    "A chest X-ray of an adult, taken from the front: a PNG or JPG image.",
    [_c("clear", "No sign seen", S.NONE, normal=True), _c("tuberculosis", "Looks like tuberculosis", S.HIGH)],
    color=False,
)  # fmt: skip

STONE = _photo(
    "kidney-stone", "Kidney stone, cyst or tumour", "Kidneys", 0.41,
    "Looks at one CT slice of the kidneys for stones, cysts and tumours.",
    "One CT slice that shows the kidneys: a PNG or JPG image.",
    [
        _c("normal", "Nothing seen", S.NONE, normal=True),
        _c("cyst", "Looks like a cyst", S.LOW),
        _c("stone", "Looks like a kidney stone", S.MODERATE),
        _c("tumor", "Looks like a tumour", S.HIGH),
    ],
    color=False,
)  # fmt: skip

CERVICAL = _photo(
    "cervical", "Cervical smear", "Cervix", 0.495,
    "Looks at one cell of a Pap smear for changes that can lead to cancer.",
    "One stained cell, cut out of a Pap smear: a PNG, JPG or BMP image.",
    [
        _c("usual", "Looks like a healthy cell", S.NONE, normal=True),
        _c("virus", "Looks changed by HPV", S.MODERATE),
        _c("abnormal", "Looks abnormal", S.HIGH),
    ],
)  # fmt: skip

SICKLE = _photo(
    "sickle-cell", "Sickle cell", "Blood", 0.58,
    "Looks for sickle-shaped cells in a blood smear.",
    "A blood smear photographed through a microscope, with the whole round view: a PNG or JPG image.",
    [_c("clear", "No sickle cells seen", S.NONE, normal=True), _c("sickle", "Looks like sickle cells", S.HIGH)],
)  # fmt: skip

FRACTURE = DiseaseSpec(
    id="fracture",
    name="Broken bone",
    organ="Bones",
    height=0.82,
    modality=Modality.IMAGE,
    description="Marks breaks on X-rays of arms, legs, hips and shoulders.",
    image_hint="One X-ray of an arm, hand, leg, foot, hip or shoulder: a PNG or JPG image.",
    unit="image",
    finding="Break",
    classes=[_c("none", "No break marked", S.NONE, normal=True), _c("fracture", "Looks like a break", S.HIGH)],
)

PCOS = DiseaseSpec(
    id="pcos",
    name="Polycystic ovaries",
    organ="Ovaries",
    height=0.475,
    modality=Modality.TABULAR,
    description="Looks for signs of polycystic ovary syndrome before an ultrasound is made.",
    classes=[_c("lower", "Fewer signs", S.NONE, normal=True), _c("pcos", "Signs of polycystic ovaries", S.MODERATE)],
    features=[
        _num("Age", "Age", "About you", "years", 18, 50, 1, 31),
        _num("BMI", "Body mass index", "About you", "kg/m²", 12, 60, 0.1, 24, "Weight in kg divided by height in m, twice"),
        _pick("Irregular", "Periods", "What you notice", _yes_no("Irregular", "Regular")),
        _num("CycleDays", "Days a period lasts", "What you notice", "days", 0, 14, 1, 5),
        _pick("WeightGain", "Gaining weight", "What you notice", _yes_no()),
        _pick("HairGrowth", "More hair on the face or body", "What you notice", _yes_no()),
        _pick("SkinDarkening", "Dark patches of skin", "What you notice", _yes_no(), "Often on the neck or under the arms"),
        _pick("HairLoss", "Losing hair on the head", "What you notice", _yes_no()),
        _pick("Pimples", "Acne", "What you notice", _yes_no()),
        _num("AMH", "Anti-Müllerian hormone (AMH)", "Blood test", "ng/ml", 0, 70, 0.1, 3.7),
    ],
)

DEFINITIONS: list[DiseaseSpec] = [
    BRAIN, BLEED, MS, COVID, LIVER_TUMOUR, KIDNEY_TUMOUR, STROKE, SEIZURE, PARKINSONS, THYROID, PNEUMONIA, HEART, RHYTHM, BREAST, BREAST_LUMP, LIVER, HEPATITIS_C, KIDNEY, DIABETES, BOWEL, SPINE,
    APPENDICITIS, FETAL, MATERNAL, MALARIA, LEUKAEMIA, SEPSIS, SKIN, MPOX, KNEE, RETINA, FOOT_ULCER, NAILS,
    ANAEMIA, EAR, DENTAL, THROAT, NODULE, TUBERCULOSIS, STONE, PCOS, CERVICAL, SICKLE, FRACTURE,
]  # fmt: skip


def _p(id: str, name: str, organ: str, height: float, modality: Modality, source: str) -> PlannedDisease:
    return PlannedDisease(id=id, name=name, organ=organ, height=height, modality=modality, source=source)


STACK, IMAGE, VALUES = Modality.STACK, Modality.IMAGE, Modality.TABULAR

# Datasets located but not yet checked or trained on.
PLANNED: list[PlannedDisease] = [
    _p("hair-loss", "Hair loss", "Scalp", 0.0, IMAGE, "Norwood-scale photos"),
    _p(
        "autism",
        "Autism screening",
        "Brain",
        0.055,
        VALUES,
        "No fitting data yet: the public set only repeats a questionnaire's score",
    ),
    _p("lung-nodule", "Lung nodule", "Lungs", 0.235, STACK, "LUNA16 CT"),
    _p("heart-failure", "Heart failure", "Heart", 0.265, STACK, "EchoNet-Dynamic video"),
    _p("pancreas-tumour", "Pancreas tumour", "Pancreas", 0.39, STACK, "Pancreas CT"),
    _p("prostate", "Prostate cancer", "Prostate", 0.5, IMAGE, "PANDA biopsies"),
]
