"""Curated, offline insight provider.

Used when no LLM key is configured or the LLM call fails, so every analysis still returns guidance.
Content is deliberately general - it describes what clinicians typically consider, not a care plan.
"""

from typing import Any

from app.domain.schemas import ClinicalInsight, DiseaseSpec, InsightResult, PatientContext, Prediction, TreatmentOption
from app.insights.base import InsightProvider

BALANCED_DIET = [
    "Vegetables, fruit and whole grains at most meals",
    "Lean proteins such as fish, legumes, eggs and poultry",
    "Plenty of water unless your clinician has restricted fluids",
]
LIMIT_DIET = ["Ultra-processed foods and sugary drinks", "Alcohol", "Excess salt"]
GENERAL_LIFESTYLE = [
    "Avoid tobacco in all forms",
    "Aim for 7-9 hours of sleep",
    "Stay active within what your care team says is safe",
]

# Per-disease defaults, merged under each condition entry.
KB: dict[str, dict[str, Any]] = {
    "brain-tumor": {
        "specialist": "Neurosurgeon / neuro-oncologist",
        "warning_signs": [
            "New, severe or worsening headaches, especially on waking",
            "Seizures",
            "Sudden weakness, numbness, vision or speech changes",
            "Persistent vomiting or confusion",
        ],
        "conditions": {
            "tumor": {
                "headline": "An area that may be a tumour was marked",
                "summary": "The model marked an area that looks like the lower-grade gliomas it was trained on. Gliomas grow from "
                "the brain's supporting cells. Swelling, an old stroke, infection or multiple sclerosis can look similar on a "
                "FLAIR scan, so only a specialist with the full set of scans can say what this is.",
                "urgency": "urgent",
                "key_facts": [
                    "A scan alone cannot give the grade. That needs a tissue sample.",
                    "Many low-grade gliomas are managed for years with treatment and monitoring.",
                ],
                "next_steps": [
                    "Show the original scan to a neurologist or neurosurgeon promptly",
                    "Ask whether a contrast-enhanced MRI is needed to look at the marked area",
                    "If a tumour is suspected, a biopsy or surgery confirms the type and grade",
                ],
                "treatment_options": [
                    ("Watchful monitoring", "Regular scans, for some small or slow-growing tumours."),
                    ("Surgery", "Removing as much as is safe is often the first step."),
                    ("Radiotherapy", "Often used after surgery, depending on grade and what remains."),
                    ("Chemotherapy", "Sometimes combined with radiotherapy."),
                ],
                "lifestyle": ["Do not drive until cleared if you have had a seizure", *GENERAL_LIFESTYLE],
                "questions": [
                    "What else could this area be?",
                    "Which further scans or tests do I need?",
                    "If it is a tumour, what are the risks of surgery to speech, movement or vision?",
                ],
            },
        },
    },
    "lung-cancer": {
        "specialist": "Pulmonologist / thoracic oncologist",
        "warning_signs": [
            "Coughing up blood",
            "Breathlessness that is new or worsening",
            "Chest pain, unexplained weight loss or persistent hoarseness",
        ],
        "diet_recommended": [
            "Protein- and calorie-dense meals to maintain weight during treatment",
            "Small frequent meals if appetite is low",
            *BALANCED_DIET[:1],
        ],
        "lifestyle": [
            "Stop smoking now - it improves treatment outcomes even after diagnosis",
            "Pulmonary rehabilitation or gentle daily walking",
            "Get vaccinated against flu and pneumococcus",
        ],
        "_cancer": {
            "urgency": "urgent",
            "next_steps": [
                "Urgent referral to a lung cancer specialist team",
                "Contrast CT of chest and upper abdomen; PET-CT for staging",
                "Biopsy (bronchoscopy or CT-guided) to confirm cell type",
                "Molecular testing (e.g. EGFR, ALK, PD-L1) to guide therapy",
            ],
            "treatment_options": [
                ("Surgery", "Lobectomy or smaller resection for early-stage disease."),
                ("Radiotherapy", "Including stereotactic radiotherapy for small tumors."),
                ("Chemotherapy", "Often combined with other treatments."),
                ("Targeted therapy", "For tumors with specific driver mutations."),
                ("Immunotherapy", "Checkpoint inhibitors, chosen partly by PD-L1 status."),
            ],
            "questions": [
                "What stage is the cancer?",
                "Has molecular testing been done on the tumor?",
                "What is the goal of treatment - cure or control?",
            ],
        },
        "conditions": {
            "adenocarcinoma": {
                "headline": "Features consistent with lung adenocarcinoma",
                "summary": "Adenocarcinoma is the most common type of non-small cell lung cancer and often starts in the "
                "outer parts of the lung. It is also the type most likely to carry targetable mutations.",
                "key_facts": [
                    "Adenocarcinoma is the most frequent lung cancer subtype, including in people who never smoked.",
                    "Driver mutations such as EGFR or ALK are found in a meaningful share of cases.",
                    "Stage at diagnosis is the strongest predictor of outcome.",
                ],
            },
            "large_cell_carcinoma": {
                "headline": "Features consistent with large cell carcinoma",
                "summary": "Large cell carcinoma is a less common, often fast-growing type of non-small cell lung cancer. "
                "Prompt staging and treatment planning are important.",
                "key_facts": [
                    "It accounts for a small share of non-small cell lung cancers.",
                    "It tends to grow and spread more quickly than other subtypes.",
                    "Specialist pathology is needed to separate it from neuroendocrine tumors.",
                ],
            },
            "squamous_cell_carcinoma": {
                "headline": "Features consistent with squamous cell carcinoma",
                "summary": "Squamous cell lung carcinoma usually begins in the central airways and is strongly linked to " "smoking.",
                "key_facts": [
                    "It is the second most common non-small cell lung cancer subtype.",
                    "It is closely associated with tobacco exposure.",
                    "Immunotherapy has become an important option for advanced disease.",
                ],
            },
        },
    },
    "chest-xray": {
        "specialist": "Pulmonologist",
        "warning_signs": [
            "Severe breathlessness or breathing that is getting worse",
            "Lips or face turning bluish",
            "Confusion, chest pain or very high fever",
        ],
        "diet_recommended": ["Plenty of fluids", "Easy-to-digest, nutritious meals", "Fruit and vegetables rich in vitamin C"],
        "diet_avoid": ["Alcohol", "Smoking or vaping"],
        "conditions": {
            "covid19": {
                "headline": "Lung changes consistent with COVID-19 pneumonia",
                "summary": "The image shows patterns often seen with COVID-19 lung involvement. A PCR or antigen test is "
                "needed to confirm infection.",
                "urgency": "urgent",
                "key_facts": [
                    "Most people recover at home, but lung involvement warrants closer monitoring.",
                    "Older age and chronic conditions increase the risk of severe illness.",
                    "Antiviral treatment works best when started early.",
                ],
                "next_steps": [
                    "Take a COVID-19 test and contact your doctor",
                    "Monitor oxygen saturation with a pulse oximeter if available",
                    "Isolate to protect others",
                ],
                "treatment_options": [
                    ("Supportive care", "Rest, fluids and fever control."),
                    ("Antivirals", "May be offered to people at higher risk of severe disease."),
                    ("Hospital care", "Oxygen and other treatments if oxygen levels drop."),
                ],
                "lifestyle": ["Rest and pace your recovery", "Isolate while infectious", "Keep vaccinations up to date"],
                "questions": ["Am I eligible for antiviral treatment?", "At what oxygen level should I seek care?"],
            },
            "pneumonia_bacterial": {
                "headline": "Findings consistent with bacterial pneumonia",
                "summary": "Bacterial pneumonia is a lung infection that usually responds well to antibiotics when "
                "diagnosed and treated promptly.",
                "urgency": "urgent",
                "key_facts": [
                    "Streptococcus pneumoniae is the most common bacterial cause.",
                    "Most otherwise healthy adults improve within days of starting antibiotics.",
                    "Vaccines reduce the risk of pneumococcal pneumonia.",
                ],
                "next_steps": [
                    "See a doctor today for examination and antibiotic assessment",
                    "Blood tests and oxygen saturation measurement",
                    "Follow-up X-ray if symptoms do not settle",
                ],
                "treatment_options": [
                    ("Antibiotics", "Choice depends on severity, local resistance and your history."),
                    ("Supportive care", "Fluids, rest and fever control."),
                    ("Hospital care", "For low oxygen, confusion or other severe features."),
                ],
                "lifestyle": ["Finish the full antibiotic course", "Rest and stay hydrated", *GENERAL_LIFESTYLE[:1]],
                "questions": ["Should I be treated at home or in hospital?", "When should I expect to feel better?"],
            },
            "pneumonia_viral": {
                "headline": "Findings consistent with viral pneumonia",
                "summary": "Viral pneumonia is a lung infection caused by viruses such as influenza or RSV. Antibiotics do not "
                "help unless a bacterial infection develops.",
                "urgency": "soon",
                "key_facts": [
                    "Influenza, RSV and SARS-CoV-2 are common causes.",
                    "Many cases are mild, but young children and older adults are at higher risk.",
                    "Specific antivirals exist for some viruses such as influenza.",
                ],
                "next_steps": [
                    "Consult a doctor for assessment and viral testing",
                    "Monitor breathing and oxygen levels",
                    "Seek urgent care if breathing worsens",
                ],
                "treatment_options": [
                    ("Supportive care", "Rest, fluids and fever control."),
                    ("Antivirals", "Available for some viruses, most effective early."),
                    ("Oxygen therapy", "If oxygen levels are low."),
                ],
                "lifestyle": ["Rest and stay hydrated", "Annual flu vaccination", "Wash hands often"],
                "questions": ["Which virus is likely responsible?", "Do I need an antiviral?"],
            },
            "tuberculosis": {
                "headline": "Findings consistent with pulmonary tuberculosis",
                "summary": "Tuberculosis (TB) is a bacterial infection that is curable with a full course of combination "
                "treatment. Confirmation requires sputum testing.",
                "urgency": "urgent",
                "key_facts": [
                    "TB is curable; standard treatment lasts several months.",
                    "It spreads through the air, so early diagnosis protects family and contacts.",
                    "Completing every dose prevents drug-resistant TB.",
                ],
                "next_steps": [
                    "See a doctor or TB clinic promptly",
                    "Sputum tests (smear, culture, molecular tests such as GeneXpert)",
                    "HIV testing is routinely recommended with TB",
                    "Screening of close contacts",
                ],
                "treatment_options": [
                    ("Combination antibiotics", "A multi-drug regimen taken for several months."),
                    ("Directly observed therapy", "Support to make sure no doses are missed."),
                    ("Drug-resistant TB regimens", "Specialist regimens when resistance is found."),
                ],
                "diet_recommended": ["High-protein, energy-dense meals", "Fruit and vegetables", "Adequate fluids"],
                "diet_avoid": ["Alcohol (also stresses the liver during TB treatment)", "Tobacco"],
                "lifestyle": ["Cover coughs and ventilate rooms", "Take every dose", "Report yellowing of eyes or skin"],
                "questions": ["How long until I am no longer infectious?", "Should my family be tested?"],
            },
        },
    },
    "kidney-ct": {
        "specialist": "Urologist / nephrologist",
        "warning_signs": ["Severe flank pain", "Blood in the urine", "Fever with flank pain", "Passing little or no urine"],
        "conditions": {
            "cyst": {
                "headline": "Appearance consistent with a kidney cyst",
                "summary": "Simple kidney cysts are fluid-filled sacs that are very common with age and are usually harmless.",
                "urgency": "routine",
                "key_facts": [
                    "Simple cysts are found in a large share of adults over 50.",
                    "The Bosniak classification on CT or MRI is used to assess cyst risk.",
                    "Most simple cysts need no treatment.",
                ],
                "next_steps": [
                    "Discuss the result with your doctor",
                    "Dedicated imaging to classify the cyst (Bosniak category)",
                    "Kidney function blood test",
                ],
                "treatment_options": [
                    ("Observation", "No treatment for simple, symptom-free cysts."),
                    ("Follow-up imaging", "For complex cysts."),
                    ("Drainage or surgery", "Rarely, for large or symptomatic cysts."),
                ],
                "lifestyle": ["Keep blood pressure controlled", *GENERAL_LIFESTYLE],
                "questions": ["Is this a simple or complex cyst?", "Do I need repeat imaging?"],
            },
            "stone": {
                "headline": "Appearance consistent with a kidney stone",
                "summary": "Kidney stones are hard mineral deposits. Small stones often pass on their own; larger ones may "
                "need a procedure.",
                "urgency": "soon",
                "key_facts": [
                    "Stones under about 5 mm often pass without intervention.",
                    "Without prevention, stones commonly recur.",
                    "Stone analysis guides prevention advice.",
                ],
                "next_steps": [
                    "See a doctor, urgently if you have fever or uncontrolled pain",
                    "Urine and blood tests",
                    "Strain urine to collect a stone for analysis",
                ],
                "treatment_options": [
                    ("Pain relief and hydration", "Often enough for small stones."),
                    ("Medical expulsive therapy", "Medicines that can help a stone pass."),
                    ("Shock-wave lithotripsy", "Breaks the stone with sound waves."),
                    ("Ureteroscopy", "A thin scope removes or fragments the stone."),
                ],
                "diet_recommended": ["Drink enough water to produce pale urine", "Citrus fruit", "Normal dietary calcium"],
                "diet_avoid": ["High-salt foods", "Large amounts of animal protein", "Sugary drinks"],
                "lifestyle": ["Stay well hydrated throughout the day", "Maintain a healthy weight"],
                "questions": ["How big is the stone and will it pass?", "What type of stone is it?"],
            },
            "tumor": {
                "headline": "Appearance suspicious for a kidney tumor",
                "summary": "A solid kidney mass needs specialist assessment. Many small kidney masses are found early and "
                "can be treated effectively; some are benign.",
                "urgency": "urgent",
                "key_facts": [
                    "Renal cell carcinoma is the most common kidney cancer in adults.",
                    "Many kidney tumors are found incidentally on scans done for other reasons.",
                    "Small masses are often treatable while preserving most of the kidney.",
                ],
                "next_steps": [
                    "Urgent urology referral",
                    "Contrast CT or MRI to characterise the mass",
                    "Chest imaging for staging",
                    "Biopsy in selected cases",
                ],
                "treatment_options": [
                    ("Partial nephrectomy", "Removes the tumor while preserving kidney tissue."),
                    ("Radical nephrectomy", "Removal of the whole kidney for larger tumors."),
                    ("Ablation", "Freezing or heating small tumors."),
                    ("Active surveillance", "For small masses in selected patients."),
                    ("Systemic therapy", "Targeted and immune therapies for advanced disease."),
                ],
                "lifestyle": GENERAL_LIFESTYLE,
                "questions": ["How large is the mass?", "Can part of the kidney be saved?"],
            },
        },
    },
    "malaria": {
        "specialist": "Infectious disease specialist",
        "warning_signs": ["Confusion or drowsiness", "Difficulty breathing", "Dark urine or yellow eyes", "Repeated vomiting"],
        "conditions": {
            "parasitized": {
                "headline": "Malaria parasites detected in the cell image",
                "summary": "The cell image shows features of Plasmodium infection. Malaria can become severe quickly and "
                "should be confirmed and treated the same day.",
                "urgency": "emergency",
                "key_facts": [
                    "Malaria is preventable and curable with prompt treatment.",
                    "Plasmodium falciparum can progress to severe disease within hours to days.",
                    "Diagnosis is confirmed by blood smear microscopy or rapid diagnostic test.",
                ],
                "next_steps": [
                    "Seek medical care today",
                    "Confirmatory blood smear and parasite count",
                    "Species identification to guide treatment",
                ],
                "treatment_options": [
                    ("Artemisinin-based combination therapy", "Standard first-line treatment for uncomplicated malaria."),
                    ("Intravenous artesunate", "For severe malaria, in hospital."),
                    ("Primaquine or tafenoquine", "For some species to prevent relapse."),
                ],
                "diet_recommended": ["Plenty of fluids and oral rehydration", "Light, energy-rich foods"],
                "diet_avoid": ["Alcohol"],
                "lifestyle": ["Sleep under insecticide-treated nets", "Use insect repellent", "Complete the full treatment"],
                "questions": ["Which malaria species is it?", "Do I need hospital treatment?"],
            }
        },
    },
    "heart-disease": {
        "specialist": "Cardiologist",
        "warning_signs": [
            "Chest pain or pressure, especially with breathlessness or sweating - call emergency services",
            "Fainting or near-fainting",
            "New palpitations or swelling of the legs",
        ],
        "diet_recommended": [
            "Mediterranean-style eating: vegetables, legumes, whole grains, olive oil, nuts",
            "Oily fish twice a week",
            "High-fibre foods such as oats and beans",
        ],
        "diet_avoid": ["Trans fats and processed meats", "Excess salt", "Sugary drinks and refined carbohydrates"],
        "conditions": {
            "disease": {
                "headline": "Elevated risk profile for coronary heart disease",
                "summary": "Your measurements resemble those of people with coronary heart disease in the training data. "
                "This is a risk estimate, not a diagnosis, and should be followed up with a cardiologist.",
                "urgency": "soon",
                "key_facts": [
                    "Cardiovascular disease is the leading cause of death worldwide.",
                    "Much of the risk is modifiable through blood pressure, cholesterol, smoking and activity.",
                    "Stress testing and coronary imaging can clarify the diagnosis.",
                ],
                "next_steps": [
                    "Book a cardiology review",
                    "ECG, lipid profile, HbA1c and blood pressure check",
                    "Stress test, echocardiogram or CT coronary angiography as advised",
                ],
                "treatment_options": [
                    ("Lifestyle change", "Diet, exercise, weight and smoking cessation."),
                    ("Lipid-lowering therapy", "Such as statins to reduce cardiovascular risk."),
                    ("Blood pressure control", "Medication when lifestyle measures are not enough."),
                    ("Revascularisation", "Stents or bypass surgery for significant blockages."),
                ],
                "lifestyle": [
                    "150 minutes of moderate activity per week, once cleared by your doctor",
                    "Stop smoking",
                    "Manage stress and sleep",
                ],
                "questions": ["What is my 10-year cardiovascular risk?", "Which tests do I need next?"],
            }
        },
    },
    "diabetes": {
        "specialist": "Endocrinologist / diabetologist",
        "warning_signs": ["Extreme thirst and frequent urination", "Unexplained weight loss", "Confusion or fruity-smelling breath"],
        "diet_recommended": ["Non-starchy vegetables", "Whole grains and legumes", "Lean protein and healthy fats"],
        "diet_avoid": ["Sugary drinks and sweets", "White bread, white rice and refined snacks", "Fried foods"],
        "conditions": {
            "diabetic": {
                "headline": "Measurements suggest diabetes risk",
                "summary": "Your values resemble those of people with type 2 diabetes. Diabetes is diagnosed with blood tests "
                "such as HbA1c or fasting glucose, so confirmation is the next step.",
                "urgency": "soon",
                "key_facts": [
                    "Type 2 diabetes accounts for the large majority of diabetes cases.",
                    "Weight loss and activity can delay or prevent progression from prediabetes.",
                    "Good glucose control lowers the risk of eye, kidney and nerve complications.",
                ],
                "next_steps": [
                    "See your doctor for HbA1c and fasting glucose tests",
                    "Check blood pressure, cholesterol and kidney function",
                    "Ask for referral to a diabetes education programme",
                ],
                "treatment_options": [
                    ("Lifestyle therapy", "Diet, activity and weight management are the foundation."),
                    ("Metformin", "Commonly the first medicine offered."),
                    ("Other glucose-lowering medicines", "Including options that also protect the heart and kidneys."),
                    ("Insulin", "When other treatments are not enough."),
                ],
                "lifestyle": [
                    "Aim for 150 minutes of activity per week",
                    "Lose 5-10% of body weight if overweight",
                    "Annual eye and foot checks",
                ],
                "questions": ["What is my HbA1c?", "Am I prediabetic or diabetic?"],
            }
        },
    },
    "breast-cancer": {
        "specialist": "Breast surgeon / oncologist",
        "warning_signs": ["A new lump or thickening", "Skin dimpling or redness", "Nipple discharge or inversion"],
        "conditions": {
            "malignant": {
                "headline": "Cell features suggest a malignant breast mass",
                "summary": "The aspirate features resemble malignant tumors in the training data. A core biopsy and "
                "pathology review are needed to confirm and to determine the tumor type.",
                "urgency": "urgent",
                "key_facts": [
                    "Breast cancer is the most commonly diagnosed cancer in women worldwide.",
                    "Hormone receptor and HER2 status guide treatment choices.",
                    "Cancers found at an early stage have very high survival rates.",
                ],
                "next_steps": [
                    "Urgent referral to a breast clinic",
                    "Diagnostic mammogram and ultrasound",
                    "Core needle biopsy with receptor testing",
                ],
                "treatment_options": [
                    ("Surgery", "Breast-conserving surgery or mastectomy."),
                    ("Radiotherapy", "Often after breast-conserving surgery."),
                    ("Hormone therapy", "For hormone receptor-positive cancers."),
                    ("Chemotherapy / targeted therapy", "Including HER2-targeted drugs when appropriate."),
                ],
                "lifestyle": ["Limit alcohol", "Stay physically active", "Maintain a healthy weight"],
                "questions": ["What type and stage is the cancer?", "What are the receptor results?"],
            },
            "benign": {
                "headline": "Cell features suggest a benign breast mass",
                "summary": "The aspirate features resemble benign lesions such as fibroadenomas. Benign results are still "
                "confirmed with imaging and clinical review.",
                "urgency": "routine",
                "key_facts": [
                    "Most breast lumps are benign.",
                    "Fibroadenomas and cysts are common benign causes.",
                    "Triple assessment (exam, imaging, sampling) is the standard approach.",
                ],
                "next_steps": ["Review the result with your doctor", "Confirmatory imaging", "Report any change in the lump"],
                "treatment_options": [
                    ("Observation", "Many benign lesions need no treatment."),
                    ("Excision", "If the lump grows or causes symptoms."),
                ],
                "lifestyle": ["Be breast-aware and report changes", "Attend routine screening"],
                "questions": ["Do I need follow-up imaging?", "What would make you want to remove it?"],
            },
        },
    },
    "liver-disease": {
        "specialist": "Hepatologist / gastroenterologist",
        "warning_signs": ["Yellowing of skin or eyes", "Vomiting blood or black stools", "Swollen abdomen or confusion"],
        "diet_recommended": ["Vegetables, fruit and whole grains", "Coffee in moderation may benefit the liver", "Lean protein"],
        "diet_avoid": ["Alcohol", "Sugary drinks and high-fructose foods", "Unnecessary supplements or herbal remedies"],
        "conditions": {
            "disease": {
                "headline": "Liver tests suggest possible liver disease",
                "summary": "Your liver function values resemble those of patients with liver disease. Many causes - fatty "
                "liver, alcohol, viral hepatitis - are treatable, so identifying the cause is key.",
                "urgency": "soon",
                "key_facts": [
                    "Fatty liver disease linked to metabolic health is now the most common liver condition.",
                    "Early liver damage is often reversible when the cause is removed.",
                    "Hepatitis B and C are common, testable and treatable causes.",
                ],
                "next_steps": [
                    "Repeat liver function tests with your doctor",
                    "Hepatitis B and C serology",
                    "Liver ultrasound and fibrosis assessment (e.g. elastography)",
                ],
                "treatment_options": [
                    ("Treat the cause", "Alcohol cessation, antivirals for hepatitis, weight loss for fatty liver."),
                    ("Medication review", "Stopping medicines that may harm the liver."),
                    ("Specialist monitoring", "For fibrosis or cirrhosis."),
                ],
                "lifestyle": ["Avoid alcohol", "Lose weight gradually if overweight", "Get vaccinated against hepatitis A and B"],
                "questions": ["What is causing the abnormal results?", "Is there any scarring of the liver?"],
            }
        },
    },
    "parkinsons": {
        "specialist": "Neurologist (movement disorders)",
        "warning_signs": ["Frequent falls", "Difficulty swallowing", "Sudden changes in mood or hallucinations"],
        "conditions": {
            "parkinsons": {
                "headline": "Voice features suggest possible Parkinson's disease",
                "summary": "Your voice measurements resemble those of people with Parkinson's disease. Parkinson's is a "
                "clinical diagnosis made by a neurologist from examination, not from voice data alone.",
                "urgency": "soon",
                "key_facts": [
                    "Parkinson's is the fastest-growing neurological condition worldwide.",
                    "Voice changes such as softer, monotone speech can be early signs.",
                    "Treatments can control symptoms well for many years.",
                ],
                "next_steps": [
                    "Referral to a neurologist for clinical examination",
                    "Discuss any tremor, stiffness, slowness or sleep changes",
                    "Dopamine transporter imaging in uncertain cases",
                ],
                "treatment_options": [
                    ("Levodopa and dopamine agonists", "Medicines that replace or mimic dopamine."),
                    ("Physiotherapy and speech therapy", "Including voice programmes such as LSVT LOUD."),
                    ("Deep brain stimulation", "For selected patients with advanced symptoms."),
                ],
                "lifestyle": ["Regular aerobic exercise", "Balance and strength training", "Fall-proof your home"],
                "questions": ["Could anything else explain my symptoms?", "When should treatment start?"],
            }
        },
    },
}


def _normal_entry(spec: DiseaseSpec) -> dict[str, Any]:
    return {
        "headline": f"No signs of {spec.name.lower()} detected",
        "summary": "Nothing crossed the model's cut-off. That is reassuring, but it does not rule out disease, especially if you "
        "have symptoms.",
        "urgency": "routine",
        "key_facts": [
            "Screening models can miss findings; symptoms should always be assessed in person.",
            "Results depend heavily on image or measurement quality.",
        ],
        "next_steps": [
            "Share this result with your doctor if you have any symptoms",
            "Continue routine check-ups and age-appropriate screening",
        ],
        "treatment_options": [("Nothing from this result alone", "Symptoms or other tests may still call for a closer look.")],
        "lifestyle": GENERAL_LIFESTYLE,
        "diet_recommended": BALANCED_DIET,
        "diet_avoid": LIMIT_DIET,
        "questions": ["Do my symptoms need further investigation despite this result?"],
    }


class KnowledgeBaseInsightProvider(InsightProvider):
    name = "knowledge_base"

    async def generate(self, spec: DiseaseSpec, prediction: Prediction, patient: PatientContext | None) -> InsightResult:
        disease = KB.get(spec.id, {})
        label = prediction.label
        condition = disease.get("conditions", {}).get(label.key)
        if condition is None:
            condition = _normal_entry(spec)
        elif "_cancer" in disease:
            condition = {**disease["_cancer"], **condition}

        def pick(key: str, default: Any) -> Any:
            return condition.get(key) or disease.get(key) or default

        next_steps = list(pick("next_steps", []))
        if prediction.borderline:
            next_steps.insert(0, "This result is close to the cut-off, so it could easily have gone the other way. Get it confirmed.")

        insight = ClinicalInsight(
            headline=condition["headline"],
            summary=condition["summary"],
            urgency=condition.get("urgency", "routine"),
            specialist=disease.get("specialist", "Primary care physician"),
            key_facts=pick("key_facts", []),
            next_steps=next_steps,
            treatment_options=[TreatmentOption(name=n, description=d) for n, d in pick("treatment_options", [])],
            lifestyle=pick("lifestyle", GENERAL_LIFESTYLE),
            diet_recommended=pick("diet_recommended", BALANCED_DIET),
            diet_avoid=pick("diet_avoid", LIMIT_DIET),
            warning_signs=pick("warning_signs", ["Any sudden or severe new symptom"]),
            questions_for_doctor=pick("questions", []),
        )
        return InsightResult(insight=insight, source="knowledge_base", provider=self.name)
