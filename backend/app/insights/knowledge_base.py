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
                "FLAIR scan.",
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
    "brain-bleed": {
        "specialist": "Emergency department, neurosurgeon",
        "warning_signs": [
            "The worst headache of your life, or one that comes suddenly",
            "Weakness, numbness or trouble speaking",
            "Repeated vomiting, or getting hard to wake",
            "A seizure",
        ],
        "conditions": {
            "bleed": {
                "headline": "An area that may be bleeding was marked",
                "summary": "The model marked a bright area that looks like the bleeding it learned from. Calcium, bone at the edge of a slice or a blurred picture can look the same.",
                "urgency": "emergency",
                "key_facts": [
                    "Bleeding inside the skull can get worse within hours.",
                    "Some small bleeds need only close watching.",
                ],
                "next_steps": [
                    "Get medical help now if the person had a head injury or feels unwell",
                    "Have a radiologist look at the original scan",
                    "Tell the doctors about any blood thinners",
                ],
                "treatment_options": [
                    ("Close watching", "Repeated checks and a second scan."),
                    ("Medicines", "To control blood pressure and to undo blood thinners."),
                    ("Surgery", "To take the pressure off the brain."),
                ],
                "questions": [
                    "Where is the bleeding, and is it growing?",
                    "Is surgery needed?",
                    "When is the next scan?",
                ],
            },
        },
    },
    "multiple-sclerosis": {
        "specialist": "Neurologist",
        "warning_signs": [
            "Sudden loss of vision in one eye",
            "New weakness or numbness on one side",
            "Trouble walking or keeping balance that came on over days",
        ],
        "conditions": {
            "spot": {
                "headline": "Bright spots were marked",
                "summary": "The model marked bright spots like those it learned from people with multiple sclerosis. Age, migraine and high blood pressure cause similar spots.",
                "urgency": "soon",
                "key_facts": [
                    "Spots alone do not make the diagnosis. Symptoms and other tests count too.",
                    "Treatment started early slows multiple sclerosis down.",
                ],
                "next_steps": [
                    "Take the scan to a neurologist",
                    "Write down any episodes of numbness, blurred sight or weakness",
                ],
                "treatment_options": [
                    ("Medicines that slow it down", "Fewer new attacks and spots."),
                    ("Steroids", "Shorten an attack."),
                    ("Physiotherapy", "Keeps strength and balance."),
                ],
                "questions": [
                    "Do the spots fit multiple sclerosis?",
                    "Do I need a scan with contrast or a spinal fluid test?",
                    "When should the scan be repeated?",
                ],
            },
        },
    },
    "covid-ct": {
        "specialist": "Lung specialist",
        "warning_signs": [
            "Trouble breathing at rest",
            "Blue lips or face",
            "Chest pain or confusion",
        ],
        "conditions": {
            "change": {
                "headline": "Hazy areas were marked in the lungs",
                "summary": "The model marked hazy areas like those it learned from people with COVID-19. Flu and other lung infections look much the same.",
                "urgency": "soon",
                "key_facts": [
                    "A swab test, not a scan, shows whether it is COVID-19.",
                    "Mild changes usually clear within weeks.",
                ],
                "next_steps": [
                    "Do a COVID-19 test",
                    "See a doctor if you feel unwell, and get help at once if breathing is hard",
                ],
                "treatment_options": [
                    ("Rest and fluids", "Enough for most people."),
                    ("Antiviral medicine", "For people at higher risk, within the first days."),
                    ("Oxygen", "When the lungs take up too little."),
                ],
                "questions": [
                    "What else could cause these areas?",
                    "Do I need treatment?",
                    "Should the scan be repeated?",
                ],
            },
        },
    },
    "liver-tumour": {
        "specialist": "Liver specialist",
        "warning_signs": [
            "Yellow skin or eyes",
            "Vomiting blood or black stools",
            "Severe tummy pain",
        ],
        "conditions": {
            "tumour": {
                "headline": "An area that may be a tumour was marked",
                "summary": "The model marked an area that looks like the liver tumours it learned from. Harmless lumps, such as cysts and blood vessel knots, can look alike.",
                "urgency": "soon",
                "key_facts": [
                    "Many lumps in the liver are harmless.",
                    "Other scans or a sample show what kind it is.",
                ],
                "next_steps": [
                    "Have a radiologist look at the original scan",
                    "Ask for a liver specialist",
                ],
                "treatment_options": [
                    ("Close watching", "For lumps that look harmless."),
                    ("Surgery or heat treatment", "Removes or destroys a tumour."),
                    ("Medicines", "Slow down tumours that cannot be removed."),
                ],
                "questions": [
                    "What kind of lump is it most likely?",
                    "Do I need another scan or a sample?",
                    "How well does the rest of my liver work?",
                ],
            },
        },
    },
    "kidney-tumour": {
        "specialist": "Urologist",
        "warning_signs": [
            "Blood in the urine",
            "Fever with strong pain in the side",
            "Being unable to pass urine",
        ],
        "conditions": {
            "tumour": {
                "headline": "An area that may be a tumour was marked",
                "summary": "The model marked an area that looks like the kidney tumours it learned from. Cysts and harmless lumps can look alike.",
                "urgency": "soon",
                "key_facts": [
                    "Most kidney tumours are found by chance and early.",
                    "Many small ones grow slowly.",
                ],
                "next_steps": [
                    "Have a radiologist look at the original scan",
                    "See a urologist",
                ],
                "treatment_options": [
                    ("Close watching", "For small tumours."),
                    ("Surgery", "Often only a part of the kidney is removed."),
                    ("Freezing or heat treatment", "For small tumours, without a large cut."),
                ],
                "questions": [
                    "Is it solid or a cyst?",
                    "Can part of the kidney be kept?",
                    "How do my kidneys work now?",
                ],
            },
        },
    },
    "bowel-polyp": {
        "specialist": "Gastroenterologist",
        "warning_signs": [
            "Heavy bleeding from the back passage, or black, tar-like stools",
            "Severe tummy pain with a swollen belly, and no wind or stools passing",
            "Fainting or a racing heart along with bleeding",
        ],
        "conditions": {
            "polyp": {
                "headline": "An area that may be a polyp was marked",
                "summary": "The model marked an area shaped like the polyps it learned from. Polyps are growths on the bowel lining. "
                "Most are harmless, but some turn into cancer over years, which is why doctors usually remove them. Folds, "
                "bubbles and stool can look similar.",
                "urgency": "soon",
                "key_facts": [
                    "A polyp has to be looked at under a microscope to know its type.",
                    "Removing polyps lowers the chance of bowel cancer.",
                ],
                "next_steps": [
                    "Show the footage to the doctor who did the colonoscopy",
                    "Ask whether the marked area was removed or sampled",
                    "Ask when the next colonoscopy is due",
                ],
                "treatment_options": [
                    ("Removal during colonoscopy", "The usual choice. Most polyps come off with a wire loop."),
                    ("Laboratory test", "Shows the type of polyp and whether any cells are abnormal."),
                    ("Follow-up colonoscopy", "How soon depends on the number, size and type of polyps."),
                    ("Surgery", "For the few that are too large to remove through the scope."),
                ],
                "lifestyle": ["Limit alcohol and processed meat", *GENERAL_LIFESTYLE],
                "questions": [
                    "Was the marked area a polyp, and was all of it removed?",
                    "What type was it?",
                    "Should my close relatives be checked?",
                ],
            },
        },
    },
    "breast-lump": {
        "specialist": "Breast clinic",
        "warning_signs": [
            "A breast that is hot, red and very painful, with a fever",
            "Skin that dimples, thickens or looks like orange peel",
            "Bleeding from a nipple",
        ],
        "conditions": {
            "benign": {
                "headline": "A lump was marked that looks harmless",
                "summary": "The marked lump resembles the harmless ones the model learned from, such as cysts and fibroadenomas. The "
                "model can be wrong, and some cancers look harmless on ultrasound. Every new lump needs to be checked by a doctor.",
                "urgency": "soon",
                "key_facts": [
                    "Most breast lumps are not cancer.",
                    "An image alone cannot settle it. Doctors combine it with an examination and, if needed, a sample.",
                ],
                "next_steps": [
                    "Have the lump examined by a doctor, whatever this result says",
                    "Take the original ultrasound and its report with you",
                    "Go back if the lump grows or changes",
                ],
                "treatment_options": [
                    ("Watching it", "Many harmless lumps only need another check later."),
                    ("Draining a cyst", "A thin needle removes the fluid if it hurts."),
                    ("Needle sample", "Used when the images leave any doubt."),
                ],
                "questions": ["What kind of lump is it?", "Do I need a sample taken?", "When should it be checked again?"],
            },
            "malignant": {
                "headline": "A lump was marked that looks suspicious",
                "summary": "The marked lump resembles the cancers the model learned from. That is not a diagnosis: infections, "
                "scars and some harmless lumps can look the same. Only a tissue sample can tell.",
                "urgency": "urgent",
                "key_facts": [
                    "Many suspicious-looking lumps turn out not to be cancer.",
                    "Breast cancer found early can usually be treated well.",
                ],
                "next_steps": [
                    "Contact a doctor or breast clinic within days",
                    "Take the original ultrasound and its report with you",
                    "Expect an examination, a mammogram and probably a needle sample",
                ],
                "treatment_options": [
                    ("Needle sample first", "Nothing else is decided until the lump's type is known."),
                    ("Surgery", "If it is cancer, removing the lump or the breast."),
                    ("Radiotherapy", "Often used after the lump alone is removed."),
                    ("Medicines", "Hormone, targeted or chemotherapy, depending on the type."),
                ],
                "questions": ["How soon can a sample be taken?", "What else could this be?", "Who will tell me the result, and when?"],
            },
        },
    },
    "spine": {
        "specialist": "Orthopaedic or spine specialist",
        "warning_signs": [
            "Numbness between the legs, or new trouble with bladder or bowels",
            "Weakness in a leg that is getting worse",
            "Back pain after a fall, or with fever or weight loss",
        ],
        "conditions": {
            "abnormal": {
                "headline": "The shape of the lower back looks unusual",
                "summary": "The angles resemble those of people with a slipped disc or a slipped vertebra. Many people have an "
                "unusual shape and no pain, so what matters is how it fits with your symptoms.",
                "urgency": "soon",
                "key_facts": [
                    "Most slipped discs get better within weeks without surgery.",
                    "A slipped vertebra often needs only exercise and pain relief.",
                ],
                "next_steps": [
                    "Show the X-ray and measurements to a doctor",
                    "Describe where the pain goes and what makes it worse",
                    "Ask whether an MRI would change the treatment",
                ],
                "treatment_options": [
                    ("Staying active", "Bed rest usually makes back pain last longer."),
                    ("Physiotherapy", "Exercises that strengthen the back and trunk."),
                    ("Pain relief", "Medicines or, in some cases, injections."),
                    ("Surgery", "For nerve damage, or pain that does not improve."),
                ],
                "questions": ["Does this shape explain my pain?", "Which exercises are safe for me?", "Do I need another scan?"],
            }
        },
    },
    "hepatitis-c": {
        "specialist": "Liver specialist",
        "warning_signs": [
            "Yellow skin or eyes",
            "Vomiting blood, or black stools",
            "A swollen belly, confusion or unusual sleepiness",
        ],
        "conditions": {
            "hepatitis_c": {
                "headline": "These blood tests resemble those of people with hepatitis C",
                "summary": "The pattern looks like liver damage from hepatitis C. Alcohol, fatty liver, medicines and other "
                "infections can cause the same pattern. A specific blood test for the virus gives the answer.",
                "urgency": "soon",
                "key_facts": [
                    "Tablets taken for 8 to 12 weeks cure more than 95% of people.",
                    "Many people have no symptoms for years.",
                ],
                "next_steps": [
                    "Ask for a hepatitis C antibody test and, if positive, a virus (RNA) test",
                    "Tell the doctor about alcohol and every medicine you take",
                    "Do not share razors or toothbrushes until you know",
                ],
                "treatment_options": [
                    ("Antiviral tablets", "Cure most people, with few side effects."),
                    ("Liver check", "An ultrasound or stiffness scan shows any scarring."),
                    ("Vaccines", "Against hepatitis A and B, to protect the liver."),
                ],
                "lifestyle": ["Avoid alcohol until the cause is known", *GENERAL_LIFESTYLE],
                "questions": ["Which test confirms this?", "Is there scarring already?", "Should people close to me be tested?"],
            }
        },
    },
    "thyroid-function": {
        "specialist": "GP or endocrinologist",
        "warning_signs": [
            "Extreme sleepiness, confusion or feeling very cold",
            "Slow breathing or a very slow heartbeat",
            "Swelling of the neck with trouble breathing or swallowing",
        ],
        "conditions": {
            "hypothyroid": {
                "headline": "These hormone levels suggest an underactive thyroid",
                "summary": "The pattern resembles that of people whose thyroid makes too little hormone. Illness, pregnancy and some "
                "medicines also change these levels, so doctors usually repeat the test before treating.",
                "urgency": "soon",
                "key_facts": [
                    "Tiredness, weight gain, feeling cold and low mood are common signs.",
                    "It is treated with one tablet a day.",
                ],
                "next_steps": [
                    "Have TSH and free T4 repeated",
                    "Say if you are pregnant or plan to be, because treatment is then more urgent",
                    "Bring a list of your medicines, including biotin and lithium",
                ],
                "treatment_options": [
                    ("Levothyroxine", "Replaces the missing hormone. The dose is adjusted with blood tests."),
                    ("Watching it", "Mild changes often return to normal on their own."),
                ],
                "questions": ["Should the test be repeated, and when?", "What is causing it?", "Do I need treatment now?"],
            }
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
            "parasite": {
                "headline": "The cell looks infected with malaria",
                "summary": "The cell resembles those with a malaria parasite. Specks of stain can look the same, so a laboratory has "
                "to check the whole blood smear. Malaria can become severe quickly, so this should happen the same day.",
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
    "kidney-disease": {
        "specialist": "Kidney specialist (nephrologist)",
        "warning_signs": [
            "Passing very little or no urine",
            "Shortness of breath, or fast swelling of the legs or face",
            "Confusion, or a very irregular heartbeat",
        ],
        "conditions": {
            "ckd": {
                "headline": "The tests resemble those of people with kidney disease",
                "summary": "The values look like those of people whose kidneys have worked poorly for a long time. A short illness, too little water or a medicine can cause similar results, so the tests are repeated before anyone gets the diagnosis.",
                "urgency": "soon",
                "key_facts": [
                    "It counts as chronic only when it has lasted for at least three months.",
                    "Early kidney disease usually causes no symptoms.",
                    "High blood pressure and diabetes are the most common causes.",
                ],
                "next_steps": [
                    "Show the results to a doctor and ask for the eGFR and the urine albumin to creatinine ratio",
                    "Repeat the tests after a few weeks, as advised",
                    "Ask whether any of your medicines affect the kidneys, painkillers such as ibuprofen included",
                ],
                "treatment_options": [
                    ("Blood pressure control", "Slows the damage. Some of these medicines also protect the kidneys."),
                    ("Diabetes care", "Steady blood sugar protects the small vessels of the kidney."),
                    ("SGLT2 inhibitors", "Tablets that slow kidney disease in many people."),
                    ("Dialysis or a transplant", "For the few whose kidneys stop working."),
                ],
                "questions": [
                    "How well do my kidneys work, and is that changing?",
                    "Which medicines should I avoid?",
                    "Do I need to change what I eat?",
                ],
            },
        },
    },
    "stroke-risk": {
        "specialist": "Family doctor, or a neurologist",
        "warning_signs": [
            "Face drooping on one side",
            "Weakness or numbness in one arm or leg",
            "Slurred speech or sudden confusion",
            "Sudden loss of vision, or the worst headache of your life",
        ],
        "conditions": {
            "raised": {
                "headline": "The values resemble those of people who have had a stroke",
                "summary": "This compares you with adults who had already had a stroke. Age counts most by far, so many healthy older people are flagged. It cannot say whether or when a stroke will happen.",
                "urgency": "routine",
                "key_facts": [
                    "High blood pressure is the most important cause that can be treated.",
                    "An irregular heartbeat called atrial fibrillation also raises the risk and is easy to check for.",
                    "A stroke needs an ambulance at once, even when the signs go away.",
                ],
                "next_steps": [
                    "Have your blood pressure, cholesterol and pulse checked",
                    "Ask your doctor for a proper risk estimate, such as QRISK or the ASCVD calculator",
                    "Learn the signs of a stroke, and tell the people you live with",
                ],
                "treatment_options": [
                    ("Blood pressure treatment", "Lowers the risk more than anything else."),
                    ("Statins", "Lower cholesterol and the risk of stroke and heart attack."),
                    ("Blood thinners", "For people with atrial fibrillation."),
                    ("Stopping smoking", "The risk starts to fall within months."),
                ],
                "questions": [
                    "What is my ten-year risk?",
                    "Is my heartbeat regular?",
                    "What would lower my risk most?",
                ],
            },
        },
    },
    "appendicitis": {
        "specialist": "Children's surgeon, in hospital",
        "warning_signs": [
            "Pain that keeps getting worse, or hurts with every step",
            "A hard, tense belly",
            "Pain that suddenly stops and is followed by fever",
            "A child who is drowsy, pale or cannot drink",
        ],
        "conditions": {
            "appendicitis": {
                "headline": "The signs fit appendicitis",
                "summary": "The examination and tests resemble those of children who had appendicitis. Stomach bugs and swollen glands in the belly can look the same. An ultrasound and a surgeon decide.",
                "urgency": "emergency",
                "key_facts": [
                    "A child with possible appendicitis should be seen in hospital the same day.",
                    "A burst appendix is more likely the longer it takes, above all in small children.",
                ],
                "next_steps": [
                    "Take the child to hospital now",
                    "Give nothing to eat until a doctor has seen them",
                    "Tell the doctors when the pain began and where it moved",
                ],
                "treatment_options": [
                    ("Removing the appendix", "Usually keyhole surgery, with a few days in hospital."),
                    ("Antibiotics alone", "Works for some mild cases, but it can come back."),
                    ("Watching closely", "Repeated examinations when it is not clear yet."),
                ],
                "questions": [
                    "Is an ultrasound needed?",
                    "Could antibiotics be enough?",
                    "What should make us come back?",
                ],
            },
        },
    },
    "fetal-health": {
        "specialist": "Obstetrician or midwife",
        "warning_signs": [
            "The baby moves less than usual, or not at all",
            "Bleeding from the vagina",
            "Waters breaking early",
            "Severe headache, blurred vision or strong pain in the belly",
        ],
        "conditions": {
            "suspect": {
                "headline": "The recording needs a closer look",
                "summary": "The values resemble recordings that three obstetricians called suspicious or abnormal. Many of these babies are well: a sleeping baby or a medicine can cause the same pattern.",
                "urgency": "urgent",
                "key_facts": [
                    "A CTG is good at showing that a baby is well, and less good at showing that one is not.",
                    "It is always read together with the pregnancy as a whole.",
                ],
                "next_steps": [
                    "Show the recording to a midwife or an obstetrician today",
                    "Say whether the baby moves as much as usual",
                    "Go to the maternity unit at once if the movements have slowed",
                ],
                "treatment_options": [
                    ("Repeating the recording", "Often after changing position, drinking or a rest."),
                    ("Ultrasound", "Checks the blood flow, the fluid and the movements."),
                    ("Early birth", "When the baby is safer outside."),
                ],
                "questions": [
                    "What in the recording stands out?",
                    "When will it be repeated?",
                    "How often should I feel the baby move?",
                ],
            },
        },
    },
    "maternal-risk": {
        "specialist": "Obstetrician or midwife",
        "warning_signs": [
            "Severe headache, blurred vision, or sudden swelling of the face or hands",
            "Bleeding from the vagina",
            "The baby moves less than usual",
            "Fever, or shortness of breath",
        ],
        "conditions": {
            "high": {
                "headline": "The measurements resemble high-risk pregnancies",
                "summary": "Blood pressure and blood sugar count most here. High values are common in pregnancy and usually treatable, but they need more frequent checks.",
                "urgency": "urgent",
                "key_facts": [
                    "High blood pressure after the 20th week can be a sign of pre-eclampsia, which needs quick treatment.",
                    "Diabetes that starts in pregnancy usually goes away after the birth.",
                ],
                "next_steps": [
                    "Call your midwife or doctor today with these values",
                    "Have the blood pressure measured again after a rest",
                    "Ask for a urine test for protein and a blood sugar test",
                ],
                "treatment_options": [
                    ("More frequent checks", "Of blood pressure, urine, blood sugar and the baby."),
                    ("Blood pressure medicine", "Several are safe in pregnancy."),
                    ("Diet, movement or insulin", "For high blood sugar."),
                ],
                "questions": [
                    "Which of these values worries you?",
                    "How often should I be checked?",
                    "When should I call straight away?",
                ],
            },
        },
    },
    "sepsis": {
        "specialist": "Intensive care team",
        "warning_signs": [
            "Confusion or slurred speech",
            "Very fast breathing, or skin that is blotchy, blue or pale",
            "Very low blood pressure",
            "No urine for a day",
        ],
        "conditions": {
            "sepsis": {
                "headline": "The measurements resemble those of people about to get sepsis",
                "summary": "Sepsis is the body's extreme reaction to an infection. The model looks for changes some hours before it shows. Pain, surgery and many other illnesses cause similar values, so many alarms are false.",
                "urgency": "emergency",
                "key_facts": [
                    "Sepsis is treated best in the first hour.",
                    "No single test proves it.",
                ],
                "next_steps": [
                    "Tell the doctor in charge now",
                    "Look for the source of an infection",
                    "Take blood cultures and measure lactate",
                ],
                "treatment_options": [
                    ("Antibiotics", "As soon as possible, first against many germs."),
                    ("Fluids and medicines for blood pressure", "Keep blood flowing to the organs."),
                    ("Treating the source", "Such as draining an abscess or removing a line."),
                ],
                "questions": [
                    "Is there an infection, and where?",
                    "What did the lactate show?",
                    "What is being done to find the cause?",
                ],
            },
        },
    },
    "pneumonia": {
        "specialist": "Paediatrician",
        "warning_signs": [
            "Fast or laboured breathing, or skin pulling in between the ribs",
            "Blue or grey lips",
            "A child who is hard to wake, or will not drink",
        ],
        "conditions": {
            "virus": {
                "headline": "The X-ray looks like viral pneumonia",
                "summary": "The lungs resemble those of children with viral pneumonia. An X-ray alone cannot tell a virus from "
                "bacteria for certain, so a doctor has to examine the child.",
                "urgency": "urgent",
                "key_facts": ["Viruses cause many pneumonias in small children.", "Antibiotics do not work against viruses."],
                "next_steps": [
                    "Have the child examined by a doctor today",
                    "Take the X-ray with you",
                    "Offer small drinks often",
                ],
                "treatment_options": [
                    ("Rest and fluids", "Enough for many children, with a check on how they breathe."),
                    ("Oxygen", "Given in hospital when the oxygen level is low."),
                    ("Antibiotics", "Started when bacteria cannot be ruled out."),
                ],
                "questions": ["Is it a virus or bacteria?", "Can we treat it at home?", "What should make us come back?"],
            },
            "bacteria": {
                "headline": "The X-ray looks like bacterial pneumonia",
                "summary": "The lungs resemble those of children with bacterial pneumonia. It usually responds well to antibiotics, "
                "but it can get worse quickly without them.",
                "urgency": "emergency",
                "key_facts": ["Most children recover fully with treatment.", "An X-ray alone cannot prove which germ it is."],
                "next_steps": [
                    "Have the child seen by a doctor today",
                    "Take the X-ray with you",
                    "Give the full course of any antibiotic that is prescribed",
                ],
                "treatment_options": [
                    ("Antibiotics", "The main treatment, as a syrup or into a vein."),
                    ("Oxygen and fluids", "Given in hospital if breathing or drinking is difficult."),
                ],
                "questions": ["Which antibiotic, and for how long?", "Does my child need hospital care?", "When should it improve?"],
            },
        },
    },
    "skin": {
        "specialist": "Dermatologist",
        "warning_signs": [
            "A spot that grows or changes shape or colour",
            "A spot that bleeds, or a sore that does not heal within four weeks",
            "A new dark streak under a nail",
        ],
        "conditions": {
            "akiec": {
                "headline": "The spot looks like sun damage that can turn into cancer",
                "summary": "It resembles actinic keratosis or Bowen's disease: early changes in the top layer of the skin. They are "
                "usually easy to treat, and some turn into skin cancer if left alone.",
                "urgency": "soon",
                "key_facts": ["It comes from years of sun.", "Treated at this stage, it is rarely dangerous."],
                "next_steps": ["Show the spot to a doctor", "Take a photo with a ruler next to it", "Protect your skin from the sun"],
                "treatment_options": [
                    ("Freezing", "Quick, for single spots."),
                    ("Cream", "Treats a larger area over some weeks."),
                    ("Light therapy", "A cream and a lamp remove damaged cells."),
                ],
                "questions": ["Do I need a sample taken?", "Should the rest of my skin be checked?"],
            },
            "bcc": {
                "headline": "The spot looks like basal cell carcinoma",
                "summary": "It resembles the most common skin cancer. It grows slowly and rarely spreads, but it damages the skin "
                "around it. Only a skin sample can confirm it.",
                "urgency": "soon",
                "key_facts": ["It rarely spreads to other organs.", "Removing it usually cures it."],
                "next_steps": [
                    "Book an appointment with a dermatologist within weeks",
                    "Take a photo with a ruler next to it",
                    "Have all of your skin checked",
                ],
                "treatment_options": [
                    ("Cutting it out", "The most common treatment."),
                    ("Cream or freezing", "Sometimes enough for thin ones."),
                    ("Radiotherapy", "Used where surgery is difficult."),
                ],
                "questions": ["Do I need a sample taken?", "How will the scar look?", "How often should I be checked?"],
            },
            "mel": {
                "headline": "The spot looks like melanoma",
                "summary": "It resembles melanoma, a skin cancer that can spread. Many harmless moles look alike, so this is not a "
                "diagnosis. It is a reason to have the spot examined quickly.",
                "urgency": "urgent",
                "key_facts": ["Found early, melanoma can usually be cured.", "Only a skin sample can confirm it."],
                "next_steps": [
                    "See a dermatologist within days",
                    "Take a photo with a ruler next to it",
                    "Do not try to remove or treat the spot yourself",
                ],
                "treatment_options": [
                    ("Cutting it out", "The whole spot is removed and examined."),
                    ("Wider removal", "More skin around it is taken if melanoma is confirmed."),
                    ("Medicine", "Immunotherapy or targeted medicine if it has spread."),
                ],
                "questions": ["Can it be removed and examined soon?", "How deep is it?", "Should my family be checked?"],
            },
        },
    },
    "retina": {
        "specialist": "Eye doctor (ophthalmologist)",
        "warning_signs": [
            "Sudden loss of sight",
            "A shower of new dark spots or flashes",
            "A curtain or shadow across your view",
        ],
        "conditions": {
            "mild": {
                "headline": "Early changes from diabetes",
                "summary": "The photo resembles eyes that specialists put into this grade. Diabetes damages the small vessels at the back of the eye, usually long before sight changes.",
                "urgency": "routine",
                "key_facts": [
                    "Good sight does not rule it out: early damage causes no symptoms.",
                    "Treatment in time prevents most cases of severe sight loss.",
                ],
                "next_steps": [
                    "Book an eye check within the next months",
                    "Have both eyes checked with widened pupils",
                    "Ask for your latest HbA1c and blood pressure",
                ],
                "treatment_options": [
                    ("Better blood sugar and blood pressure", "Slows the damage at every stage."),
                    ("Injections into the eye", "Dry up leaks and stop new vessels."),
                    ("Laser treatment", "Seals or shrinks fragile vessels."),
                ],
                "questions": [
                    "Which grade do I have in each eye?",
                    "Is the centre of my sight affected?",
                    "When is the next check?",
                ],
            },
            "moderate": {
                "headline": "Clear changes from diabetes",
                "summary": "The photo resembles eyes that specialists put into this grade. Diabetes damages the small vessels at the back of the eye, usually long before sight changes.",
                "urgency": "soon",
                "key_facts": [
                    "Good sight does not rule it out: early damage causes no symptoms.",
                    "Treatment in time prevents most cases of severe sight loss.",
                ],
                "next_steps": [
                    "Book an eye specialist within weeks",
                    "Have both eyes checked with widened pupils",
                    "Ask for your latest HbA1c and blood pressure",
                ],
                "treatment_options": [
                    ("Better blood sugar and blood pressure", "Slows the damage at every stage."),
                    ("Injections into the eye", "Dry up leaks and stop new vessels."),
                    ("Laser treatment", "Seals or shrinks fragile vessels."),
                ],
                "questions": [
                    "Which grade do I have in each eye?",
                    "Is the centre of my sight affected?",
                    "When is the next check?",
                ],
            },
            "severe": {
                "headline": "Severe changes from diabetes",
                "summary": "The photo resembles eyes that specialists put into this grade. Diabetes damages the small vessels at the back of the eye, usually long before sight changes.",
                "urgency": "urgent",
                "key_facts": [
                    "Good sight does not rule it out: early damage causes no symptoms.",
                    "Treatment in time prevents most cases of severe sight loss.",
                ],
                "next_steps": [
                    "See an eye specialist within days",
                    "Have both eyes checked with widened pupils",
                    "Ask for your latest HbA1c and blood pressure",
                ],
                "treatment_options": [
                    ("Better blood sugar and blood pressure", "Slows the damage at every stage."),
                    ("Injections into the eye", "Dry up leaks and stop new vessels."),
                    ("Laser treatment", "Seals or shrinks fragile vessels."),
                ],
                "questions": [
                    "Which grade do I have in each eye?",
                    "Is the centre of my sight affected?",
                    "When is the next check?",
                ],
            },
            "proliferative": {
                "headline": "New vessels may be growing",
                "summary": "The photo resembles eyes that specialists put into this grade. Diabetes damages the small vessels at the back of the eye, usually long before sight changes.",
                "urgency": "urgent",
                "key_facts": [
                    "Good sight does not rule it out: early damage causes no symptoms.",
                    "Treatment in time prevents most cases of severe sight loss.",
                ],
                "next_steps": [
                    "See an eye specialist this week, or today if your sight has changed",
                    "Have both eyes checked with widened pupils",
                    "Ask for your latest HbA1c and blood pressure",
                ],
                "treatment_options": [
                    ("Better blood sugar and blood pressure", "Slows the damage at every stage."),
                    ("Injections into the eye", "Dry up leaks and stop new vessels."),
                    ("Laser treatment", "Seals or shrinks fragile vessels."),
                ],
                "questions": [
                    "Which grade do I have in each eye?",
                    "Is the centre of my sight affected?",
                    "When is the next check?",
                ],
            },
        },
    },
    "leukaemia": {
        "specialist": "Blood specialist (haematologist)",
        "warning_signs": [
            "Fever together with a low blood count",
            "Bleeding that does not stop",
            "Many small red or purple spots on the skin",
            "Shortness of breath at rest",
        ],
        "conditions": {
            "blast": {
                "headline": "The cell looks like a leukaemia cell",
                "summary": "It resembles the immature cells found in acute lymphoblastic leukaemia. Healthy young cells can look very similar, so one cell proves nothing.",
                "urgency": "urgent",
                "key_facts": [
                    "The diagnosis needs a count of many cells and tests of their surface and genes.",
                    "Most children with this leukaemia are cured today.",
                ],
                "next_steps": [
                    "Have a haematologist look at the whole smear",
                    "Ask for a full blood count",
                    "Ask for flow cytometry if the count is unusual",
                ],
                "treatment_options": [
                    ("Chemotherapy", "Given in several phases over two to three years."),
                    ("Targeted medicines", "For some genetic types."),
                    ("Stem cell transplant", "When the disease comes back or the risk is high."),
                ],
                "questions": [
                    "How many cells look like this?",
                    "Which type is it?",
                    "How soon does treatment start?",
                ],
            },
        },
    },
    "mpox": {
        "specialist": "Family doctor, or a skin or sexual health clinic",
        "warning_signs": [
            "Sores in or near the eyes",
            "Trouble breathing or swallowing",
            "Confusion or a stiff neck",
            "A rash in someone pregnant, very young or with a weak immune system",
        ],
        "conditions": {
            "mpox": {
                "headline": "The rash looks like mpox",
                "summary": "It resembles photos of mpox more than those of chickenpox and measles. Only a swab from a spot can tell for certain.",
                "urgency": "urgent",
                "key_facts": [
                    "It spreads by close contact with the skin, and by sharing bedding or towels.",
                    "Most people get well within two to four weeks.",
                ],
                "next_steps": [
                    "Call before you visit, so that others can be protected",
                    "Avoid close contact, and cover the spots",
                    "Ask for a swab test",
                ],
                "treatment_options": [
                    ("Care at home", "Rest, fluids and pain relief are enough for most people."),
                    ("Antiviral medicine", "For severe cases."),
                    ("Vaccination of contacts", "Works best within four days of contact."),
                ],
                "questions": [
                    "Can I be tested today?",
                    "How long should I stay away from others?",
                    "Who should I tell?",
                ],
            },
        },
    },
    "foot-ulcer": {
        "specialist": "Diabetic foot clinic",
        "warning_signs": [
            "Spreading redness, warmth or swelling",
            "Fever or feeling ill",
            "Black or blue skin",
            "A bad smell or pus",
        ],
        "conditions": {
            "ulcer": {
                "headline": "This looks like an open foot wound",
                "summary": "It resembles foot ulcers of people with diabetes. Such wounds often hurt little, because the nerves are damaged, and get worse unnoticed.",
                "urgency": "urgent",
                "key_facts": [
                    "A foot ulcer needs treatment within a day or two, even when it does not hurt.",
                    "Taking the pressure off is what heals it.",
                ],
                "next_steps": [
                    "Call your diabetic foot clinic or doctor today",
                    "Keep weight off that foot",
                    "Cover it with a clean, dry dressing",
                ],
                "treatment_options": [
                    ("Taking off the pressure", "A special shoe, boot or cast."),
                    ("Cleaning the wound", "A specialist removes dead skin."),
                    ("Antibiotics", "When it is infected."),
                    ("Improving blood flow", "When the arteries are narrow."),
                ],
                "questions": [
                    "Is it infected?",
                    "How good is the blood flow?",
                    "Which shoe should I wear?",
                ],
            },
        },
    },
    "nails": {
        "specialist": "Skin doctor (dermatologist)",
        "warning_signs": [
            "A dark stripe that grows wider or spreads to the skin",
            "Blue nails with trouble breathing or chest pain",
            "A finger that turns cold, white or blue and hurts",
        ],
        "conditions": {
            "pitting": {
                "headline": "Small dents in the nail",
                "summary": "Tiny dents like these often go with psoriasis, eczema or patchy hair loss.",
                "urgency": "routine",
                "key_facts": [
                    "One or two dents are common and harmless.",
                ],
                "next_steps": [
                    "Show it to a doctor if there are many dents or your joints hurt",
                ],
                "treatment_options": [
                    ("Creams", "Steroid or vitamin D creams at the base of the nail."),
                    ("Treating the cause", "Such as psoriasis."),
                ],
                "questions": [
                    "What is causing this?",
                    "Do I need further tests?",
                    "Can it be treated?",
                ],
            },
            "ram_horn": {
                "headline": "A thick, curved nail",
                "summary": "The nail resembles a ram's horn nail, usually caused by pressure, age or poor blood flow.",
                "urgency": "routine",
                "key_facts": [
                    "It is not dangerous by itself, but can press on the toe.",
                ],
                "next_steps": [
                    "Have it trimmed by a foot specialist",
                    "Do not cut it yourself if you have diabetes",
                ],
                "treatment_options": [
                    ("Regular trimming", "With special tools."),
                    ("Removing the nail", "When it keeps coming back."),
                ],
                "questions": [
                    "What is causing this?",
                    "Do I need further tests?",
                    "Can it be treated?",
                ],
            },
            "clubbing": {
                "headline": "The fingertip looks widened",
                "summary": "Rounded nails on wide fingertips can be a sign of long-term lung, heart or bowel disease. Some families simply have them.",
                "urgency": "soon",
                "key_facts": [
                    "It develops slowly, over months or years.",
                ],
                "next_steps": [
                    "See a doctor within the next weeks",
                    "Ask about a chest X-ray",
                ],
                "treatment_options": [
                    ("Treating the cause", "The nails can then slowly return to normal."),
                ],
                "questions": [
                    "What is causing this?",
                    "Do I need further tests?",
                    "Can it be treated?",
                ],
            },
            "blue": {
                "headline": "The nail looks blue",
                "summary": "Blue nails can mean cold, a bruise, or too little oxygen in the blood.",
                "urgency": "urgent",
                "key_facts": [
                    "Cold hands turn pink again when they are warmed.",
                ],
                "next_steps": [
                    "Warm the hand and look again",
                    "Get medical help today if the colour stays",
                    "Call an ambulance if breathing is hard",
                ],
                "treatment_options": [
                    ("Oxygen", "When the level in the blood is low."),
                    ("Treating the cause", "In the lungs, the heart or the vessels."),
                ],
                "questions": [
                    "What is causing this?",
                    "Do I need further tests?",
                    "Can it be treated?",
                ],
            },
            "melanoma": {
                "headline": "A dark mark that needs checking",
                "summary": "It resembles photos of melanoma under the nail. A bruise, or a harmless stripe that is common in dark skin, can look the same.",
                "urgency": "urgent",
                "key_facts": [
                    "It is rare, but easily missed.",
                    "A bruise grows out with the nail within months.",
                ],
                "next_steps": [
                    "See a skin doctor within two weeks",
                    "Take a photo with a ruler, to compare later",
                ],
                "treatment_options": [
                    ("Biopsy", "A small sample gives the answer."),
                    ("Surgery", "Removes it. Early melanoma can be cured."),
                ],
                "questions": [
                    "What is causing this?",
                    "Do I need further tests?",
                    "Can it be treated?",
                ],
            },
        },
    },
    "arrhythmia": {
        "specialist": "Cardiologist",
        "warning_signs": [
            "Fainting, or nearly fainting",
            "Chest pain or trouble breathing",
            "A racing heart that does not settle",
        ],
        "conditions": {
            "upper": {
                "headline": "Extra beats from the upper heart",
                "summary": "Some beats came early and look like they start in the upper chambers. They are usually harmless, but many of them can point to atrial fibrillation.",
                "urgency": "soon",
                "key_facts": [
                    "Almost everyone has some extra beats, and most never notice them.",
                    "They matter more when there are many, or when the heart is already ill.",
                ],
                "next_steps": [
                    "Show the recording to a doctor",
                    "Note when you feel it, and what you drank, took or did before",
                    "Ask whether a longer recording or an ultrasound of the heart is needed",
                ],
                "treatment_options": [
                    ("No treatment", "Usually enough when the heart is healthy."),
                    ("Fewer triggers", "Such as alcohol, caffeine or lack of sleep."),
                    ("Medicines", "Beta blockers calm many extra beats."),
                    ("Ablation", "A small procedure that switches off the spot they come from."),
                ],
                "questions": [
                    "How many extra beats do I have in a day?",
                    "Is my heart healthy otherwise?",
                    "Do I need treatment?",
                ],
            },
            "lower": {
                "headline": "Extra beats from the lower heart",
                "summary": "Some beats are wide and look like they start in the lower chambers. A few are common in healthy people. Many, or several in a row, need a check of the heart.",
                "urgency": "urgent",
                "key_facts": [
                    "Almost everyone has some extra beats, and most never notice them.",
                    "They matter more when there are many, or when the heart is already ill.",
                ],
                "next_steps": [
                    "Show the recording to a doctor",
                    "Note when you feel it, and what you drank, took or did before",
                    "Ask whether a longer recording or an ultrasound of the heart is needed",
                ],
                "treatment_options": [
                    ("No treatment", "Usually enough when the heart is healthy."),
                    ("Fewer triggers", "Such as alcohol, caffeine or lack of sleep."),
                    ("Medicines", "Beta blockers calm many extra beats."),
                    ("Ablation", "A small procedure that switches off the spot they come from."),
                ],
                "questions": [
                    "How many extra beats do I have in a day?",
                    "Is my heart healthy otherwise?",
                    "Do I need treatment?",
                ],
            },
        },
    },
    "epilepsy": {
        "specialist": "Neurologist",
        "warning_signs": [
            "A seizure that lasts longer than 5 minutes",
            "A second seizure before the person is awake again",
            "A first seizure ever",
            "A seizure in water, or with an injury",
        ],
        "conditions": {
            "seizure": {
                "headline": "Some seconds look like a seizure",
                "summary": "These seconds resemble recordings made during epileptic seizures. Muscle movement, a loose electrode or chewing can cause similar waves.",
                "urgency": "urgent",
                "key_facts": [
                    "One seizure does not mean epilepsy.",
                    "About two thirds of people with epilepsy become free of seizures with medicine.",
                ],
                "next_steps": [
                    "Have a neurologist read the whole recording, with all channels",
                    "Write down what happened, or film it next time",
                    "Do not drive until a doctor says it is safe",
                ],
                "treatment_options": [
                    ("Medicines", "The right one depends on the kind of seizure."),
                    ("Surgery", "An option when medicines fail and the source is known."),
                    ("Nerve stimulation or a special diet", "For some people when nothing else helps."),
                ],
                "questions": [
                    "Which kind of seizure was it?",
                    "Do I need medicine?",
                    "When can I drive again?",
                ],
            },
        },
    },
    "anaemia": {
        "specialist": "Family doctor",
        "warning_signs": [
            "Shortness of breath at rest, or chest pain",
            "Black stools, or blood in the stool",
            "Fainting",
        ],
        "conditions": {
            "anaemia": {
                "headline": "The eyelid looks pale",
                "summary": "A pale inner eyelid can mean too little haemoglobin, the part of blood that carries oxygen. Light and camera change the colour, so only a blood test can tell.",
                "urgency": "routine",
                "key_facts": [
                    "Too little iron is the most common cause.",
                    "Tiredness, cold hands and shortness of breath on the stairs are typical signs.",
                ],
                "next_steps": [
                    "Ask for a blood count",
                    "Take the photo again in daylight and compare",
                    "Tell the doctor about heavy periods, a pregnancy or a diet without meat",
                ],
                "treatment_options": [
                    ("Iron tablets", "For too little iron, usually for some months."),
                    ("Vitamin B12 or folic acid", "When one of these is missing."),
                    ("Treating the cause", "Such as heavy periods or a bleeding stomach."),
                ],
                "questions": [
                    "How low is my haemoglobin?",
                    "What causes it?",
                    "How long do I need iron?",
                ],
            },
        },
    },
    "ear-infection": {
        "specialist": "Family doctor or ear, nose and throat doctor",
        "warning_signs": [
            "Swelling, redness or pain behind the ear",
            "A stiff neck, strong headache or high fever",
            "A drooping face or dizziness",
            "A baby under six months with fever",
        ],
        "conditions": {
            "outer": {
                "headline": "Looks like an outer ear infection",
                "summary": "The ear canal looks inflamed. It often follows swimming or cleaning with cotton buds.",
                "urgency": "routine",
                "key_facts": [
                    "Pulling the ear usually hurts.",
                    "It is treated with drops, not with tablets.",
                ],
                "next_steps": [
                    "Keep the ear dry",
                    "See a doctor for drops",
                    "Do not put anything into the ear",
                ],
                "treatment_options": [
                    ("Ear drops", "With an antibiotic, a steroid or both."),
                    ("Cleaning", "A doctor can remove what blocks the drops."),
                ],
                "questions": [
                    "Is the eardrum whole?",
                    "When can I swim again?",
                ],
            },
            "acute": {
                "headline": "Looks like a middle ear infection",
                "summary": "The eardrum looks red or pushed out by fluid. Many of these infections heal by themselves within three days.",
                "urgency": "soon",
                "key_facts": [
                    "It is most common in small children, after a cold.",
                    "Painkillers help more than antibiotics in the first day.",
                ],
                "next_steps": [
                    "Treat the pain",
                    "See a doctor if it is not better after two to three days, or sooner for a baby",
                    "Keep the ear dry if something runs out",
                ],
                "treatment_options": [
                    ("Painkillers", "Such as paracetamol or ibuprofen, in the right dose for the age."),
                    ("Antibiotics", "For small children, severe cases, or when it does not get better."),
                ],
                "questions": [
                    "Are antibiotics needed now?",
                    "Should the hearing be checked?",
                ],
            },
            "chronic": {
                "headline": "Looks like a long-lasting middle ear infection",
                "summary": "The eardrum looks damaged, as after an infection that lasted for months. It can harm the hearing.",
                "urgency": "soon",
                "key_facts": [
                    "A hole in the eardrum and an ear that keeps running are typical.",
                    "It often does not hurt.",
                ],
                "next_steps": [
                    "See an ear, nose and throat doctor",
                    "Have the hearing tested",
                    "Keep water out of the ear",
                ],
                "treatment_options": [
                    ("Cleaning and drops", "Dry the ear."),
                    ("Surgery", "Closes the hole and removes infected tissue."),
                ],
                "questions": [
                    "Is my hearing affected?",
                    "Do I need an operation?",
                ],
            },
        },
    },
    "dental": {
        "specialist": "Dentist",
        "warning_signs": [
            "Swelling of the face or neck",
            "Fever together with toothache",
            "Trouble opening the mouth, swallowing or breathing",
        ],
        "conditions": {
            "problem": {
                "headline": "A tooth looks like it needs treatment",
                "summary": "Something on the X-ray resembles decay, an infected root, or a tooth that is broken or stuck in the jaw.",
                "urgency": "soon",
                "key_facts": [
                    "Decay often does not hurt until it is deep.",
                    "An infection at a root can spread when it is not treated.",
                ],
                "next_steps": [
                    "Show the X-ray to a dentist",
                    "Brush twice a day with fluoride toothpaste",
                    "Take a painkiller if it hurts, and do not wait for the pain to go",
                ],
                "treatment_options": [
                    ("Filling", "Closes a hole."),
                    ("Root canal treatment", "Saves a tooth with an infected root."),
                    ("Removal", "For teeth that are broken or stuck."),
                ],
                "questions": [
                    "Which tooth is it?",
                    "Can it be saved?",
                    "Do I need a closer X-ray?",
                ],
            },
        },
    },
    "sore-throat": {
        "specialist": "Family doctor",
        "warning_signs": [
            "Trouble breathing or swallowing your own spit",
            "A muffled voice, or a swelling on one side",
            "A stiff neck or a rash",
            "No improvement after a week",
        ],
        "conditions": {
            "sore": {
                "headline": "The throat looks inflamed",
                "summary": "Redness, swelling or coating can come from a virus or from bacteria. Most sore throats are caused by viruses and are gone within a week.",
                "urgency": "routine",
                "key_facts": [
                    "Antibiotics do not help against viruses.",
                    "A swab can find streptococci, the bacteria that matter most.",
                ],
                "next_steps": [
                    "Drink enough and rest",
                    "Ask for a swab if you have fever, swollen glands and no cough",
                    "See a doctor if it gets worse after three days",
                ],
                "treatment_options": [
                    ("Painkillers", "Such as paracetamol or ibuprofen."),
                    ("Warm or cold drinks", "Soothe for a while."),
                    ("Antibiotics", "Only for a proven or very likely infection with streptococci."),
                ],
                "questions": [
                    "Do I need a swab?",
                    "Am I infectious?",
                ],
            },
        },
    },
    "thyroid-nodule": {
        "specialist": "Endocrinologist",
        "warning_signs": [
            "A nodule that grows quickly",
            "A hoarse voice that stays",
            "Trouble swallowing or breathing",
        ],
        "conditions": {
            "malignant": {
                "headline": "The nodule looks suspicious",
                "summary": "It resembles nodules in which a biopsy found cancer. The model learned from nodules that doctors already worried about, so it is quick to call one suspicious.",
                "urgency": "soon",
                "key_facts": [
                    "Around half of all adults have nodules, and most are harmless.",
                    "Most thyroid cancers grow slowly and can be cured.",
                ],
                "next_steps": [
                    "Show the ultrasound to a specialist",
                    "Ask for its TI-RADS grade",
                    "Ask whether a biopsy with a thin needle is needed",
                ],
                "treatment_options": [
                    ("Watching", "Small or low-risk nodules are measured again after some months."),
                    ("Biopsy", "A thin needle takes a few cells."),
                    ("Surgery", "Removes half or all of the thyroid."),
                ],
                "questions": [
                    "How large is it?",
                    "What is its TI-RADS grade?",
                    "Do I need a biopsy?",
                ],
            },
        },
    },
    "tuberculosis": {
        "specialist": "Lung doctor",
        "warning_signs": [
            "Coughing up blood",
            "Shortness of breath at rest",
            "Confusion, a stiff neck or a strong headache",
        ],
        "conditions": {
            "tuberculosis": {
                "headline": "The X-ray resembles tuberculosis",
                "summary": "Shadows like these can also come from pneumonia, old scars or cancer. A sample of spit shows whether the bacteria are there.",
                "urgency": "urgent",
                "key_facts": [
                    "A cough for more than two weeks, night sweats and weight loss are typical.",
                    "It can be cured with antibiotics taken for several months.",
                ],
                "next_steps": [
                    "See a doctor today or tomorrow, and call first",
                    "Wear a mask and stay away from small children until it is ruled out",
                    "Ask for tests of a spit sample",
                ],
                "treatment_options": [
                    ("Several antibiotics together", "Usually for six months."),
                    ("Preventive treatment", "For people who live together with someone ill."),
                ],
                "questions": [
                    "Am I infectious?",
                    "Which tests do I need?",
                    "Who else should be tested?",
                ],
            },
        },
    },
    "kidney-stone": {
        "specialist": "Urologist",
        "warning_signs": [
            "Pain together with fever or chills",
            "No urine",
            "Pain that no painkiller helps against",
            "Blood in the urine without pain",
        ],
        "conditions": {
            "cyst": {
                "headline": "Looks like a cyst",
                "summary": "A bubble filled with fluid. Simple cysts are common with age and almost always harmless.",
                "urgency": "routine",
                "key_facts": [
                    "About one in four people over 50 has one.",
                ],
                "next_steps": [
                    "Show the scan to a doctor",
                    "Ask whether it is a simple cyst",
                ],
                "treatment_options": [
                    ("Nothing", "Simple cysts need no treatment."),
                    ("Another scan", "When the wall looks thick or uneven."),
                ],
                "questions": [
                    "Is it a simple cyst?",
                    "Does it need another scan?",
                ],
            },
            "stone": {
                "headline": "Looks like a kidney stone",
                "summary": "Small stones usually leave with the urine. Larger ones can block it and hurt badly.",
                "urgency": "soon",
                "key_facts": [
                    "Stones up to 5 mm mostly pass by themselves.",
                    "Drinking more lowers the risk of the next one.",
                ],
                "next_steps": [
                    "Drink plenty, unless a doctor told you not to",
                    "See a doctor about the size and place of the stone",
                    "Catch the stone when it passes, so it can be tested",
                ],
                "treatment_options": [
                    ("Painkillers", "And sometimes a medicine that relaxes the ureter."),
                    ("Shock waves", "Break the stone from outside."),
                    ("Removal through the bladder", "With a thin tube and a laser."),
                ],
                "questions": [
                    "How large is it?",
                    "Will it pass by itself?",
                    "How do I prevent the next one?",
                ],
            },
            "tumor": {
                "headline": "Looks like a tumour",
                "summary": "Something solid seems to grow in the kidney. Some of these are harmless. A specialist and a scan with contrast can tell.",
                "urgency": "urgent",
                "key_facts": [
                    "Most kidney tumours are found by chance, while they are small.",
                    "Small ones can often be removed without losing the kidney.",
                ],
                "next_steps": [
                    "See a urologist within days",
                    "Take the whole scan along, not one slice",
                ],
                "treatment_options": [
                    ("Watching", "For small tumours in older people."),
                    ("Surgery", "Removes the tumour, or the kidney."),
                    ("Freezing or heating", "For small ones."),
                ],
                "questions": [
                    "Is it solid?",
                    "Has it spread?",
                    "Can the kidney be saved?",
                ],
            },
        },
    },
    "cervical": {
        "specialist": "Gynaecologist",
        "warning_signs": [
            "Bleeding after sex, between periods or after the menopause",
            "Discharge with blood or a strong smell",
            "Pain in the pelvis that stays",
        ],
        "conditions": {
            "virus": {
                "headline": "Looks changed by HPV",
                "summary": "The clear ring around the core of the cell is typical of an infection with human papillomavirus. It usually goes away by itself.",
                "urgency": "routine",
                "key_facts": [
                    "Most people have HPV at some time in their life.",
                    "Only an infection that stays for years can lead to cancer.",
                ],
                "next_steps": [
                    "Discuss the smear with a gynaecologist",
                    "Ask for an HPV test",
                ],
                "treatment_options": [
                    ("Another smear", "After some months to a year."),
                    ("Colposcopy", "A look at the cervix through a magnifier."),
                ],
                "questions": [
                    "Which type of HPV is it?",
                    "When is my next smear?",
                ],
            },
            "abnormal": {
                "headline": "Looks abnormal",
                "summary": "The cell has hardened too early, which is often seen in tissue that can turn into cancer. One cell is no diagnosis.",
                "urgency": "soon",
                "key_facts": [
                    "Early changes can be removed before cancer starts.",
                    "The vaccine protects against the most dangerous types of HPV.",
                ],
                "next_steps": [
                    "See a gynaecologist about the whole smear",
                    "Ask whether a colposcopy is needed",
                ],
                "treatment_options": [
                    ("Colposcopy with a biopsy", "Shows how deep the changes go."),
                    ("Removing the changed tissue", "A short procedure."),
                ],
                "questions": [
                    "How severe are the changes?",
                    "Do I need a biopsy?",
                ],
            },
        },
    },
    "sickle-cell": {
        "specialist": "Blood specialist (haematologist)",
        "warning_signs": [
            "Strong pain in the chest, or trouble breathing",
            "Fever above 38.5 °C",
            "Weakness on one side or trouble speaking",
            "A sudden pale colour, or a swollen belly in a child",
        ],
        "conditions": {
            "sickle": {
                "headline": "The smear shows cells shaped like a sickle",
                "summary": "Bent cells like these are typical of sickle cell disease. They can also appear in people with the harmless trait, and scratches can look alike.",
                "urgency": "soon",
                "key_facts": [
                    "It is inherited, from both parents.",
                    "A blood test called haemoglobin electrophoresis gives the answer.",
                ],
                "next_steps": [
                    "Ask for a haemoglobin electrophoresis",
                    "Drink enough and avoid getting cold",
                    "Have brothers, sisters and children tested when it is confirmed",
                ],
                "treatment_options": [
                    ("Hydroxyurea", "Lowers the number of painful crises."),
                    ("Vaccines and penicillin", "Protect small children from infections."),
                    ("Transfusions", "For severe cases."),
                    ("Stem cell transplant or gene therapy", "Can cure some people."),
                ],
                "questions": [
                    "Is it the disease or the trait?",
                    "Which vaccines do I need?",
                ],
            },
        },
    },
    "fracture": {
        "specialist": "Emergency department or orthopaedic surgeon",
        "warning_signs": [
            "Bone that shows through the skin",
            "A hand or foot that is numb, cold, pale or blue",
            "Pain that keeps getting stronger under a cast",
        ],
        "conditions": {
            "fracture": {
                "headline": "Looks like a break",
                "summary": "A line or a step in the bone looks like a fracture. Joints, growth plates in children and overlapping bones can look the same.",
                "urgency": "urgent",
                "key_facts": [
                    "Some breaks only show on an X-ray after a week or two.",
                    "Healing takes about six weeks for an arm, and longer for a leg.",
                ],
                "next_steps": [
                    "Keep it still and do not put weight on it",
                    "Cool it, with a cloth between the ice and the skin",
                    "Go to an emergency department today",
                ],
                "treatment_options": [
                    ("Cast or splint", "Holds the bone while it heals."),
                    ("Setting", "Puts the bone back into place first."),
                    ("Surgery", "Plates, screws or a nail for breaks that do not fit together."),
                ],
                "questions": [
                    "Does it need surgery?",
                    "When can I put weight on it?",
                    "What can I do against stiffness?",
                ],
            },
        },
    },
    "pcos": {
        "specialist": "Gynaecologist",
        "warning_signs": [
            "Very heavy bleeding, or a period that lasts more than ten days",
            "Sudden, strong pain in the lower belly",
            "No period for three months",
        ],
        "conditions": {
            "pcos": {
                "headline": "The answers resemble those of women with polycystic ovaries",
                "summary": "Irregular periods, more body hair and a high AMH often go together with polycystic ovary syndrome. Thyroid problems and stress can cause some of the same signs.",
                "urgency": "routine",
                "key_facts": [
                    "About one in ten women has it, and many do not know.",
                    "Most women who have it can become pregnant, some with help.",
                    "It raises the risk of diabetes.",
                ],
                "next_steps": [
                    "See a gynaecologist, and take a note of your last periods along",
                    "Ask for blood tests of the hormones and the blood sugar, and an ultrasound",
                ],
                "treatment_options": [
                    ("Movement and weight", "Losing a little weight often brings the periods back."),
                    ("The pill or other hormones", "Regulate the periods and help against acne and hair."),
                    ("Metformin", "Helps the body use sugar."),
                    ("Medicines for ovulation", "For women who want to become pregnant."),
                ],
                "questions": [
                    "Do I need an ultrasound?",
                    "How does it affect getting pregnant?",
                    "Should my blood sugar be checked?",
                ],
            },
        },
    },
    "knee-arthritis": {
        "specialist": "GP or orthopaedic specialist",
        "warning_signs": [
            "A hot, red, swollen knee with a fever",
            "A knee that cannot bear weight after a fall",
            "A swollen, painful calf",
        ],
        "conditions": {
            "grade_2": {
                "headline": "The X-ray looks like mild knee arthritis",
                "summary": "It shows early signs: small bony edges and perhaps a slightly narrower joint. Many people with such an "
                "X-ray have little or no pain.",
                "urgency": "routine",
                "key_facts": ["Moving the knee does not wear it out.", "An X-ray does not show how much a knee hurts."],
                "next_steps": [
                    "Mention it to your doctor if the knee hurts",
                    "Strengthen the thigh muscles",
                    "Keep walking, cycling or swimming",
                ],
                "treatment_options": [
                    ("Exercise", "The most useful treatment at every stage."),
                    ("Losing weight", "Takes load off the knee if you are overweight."),
                    ("Pain-relieving gel", "For days when it hurts."),
                ],
                "questions": ["Which exercises suit me?", "Do I need another X-ray later?"],
            },
            "grade_3": {
                "headline": "The X-ray looks like moderate knee arthritis",
                "summary": "The joint looks clearly narrower, with bony edges. Exercise and pain relief help most people.",
                "urgency": "soon",
                "key_facts": ["Strong muscles ease the load on the joint.", "Pain can improve although the X-ray does not."],
                "next_steps": [
                    "Discuss the X-ray with your doctor",
                    "Ask for physiotherapy",
                    "Keep moving in ways that do not hurt",
                ],
                "treatment_options": [
                    ("Physiotherapy", "Exercises made for your knee."),
                    ("Tablets or gel", "Anti-inflammatory medicine, if it is safe for you."),
                    ("Steroid injection", "Can ease a bad phase for some weeks."),
                ],
                "questions": ["Would physiotherapy help?", "Which pain medicine is safe for me?"],
            },
            "grade_4": {
                "headline": "The X-ray looks like severe knee arthritis",
                "summary": "The joint space looks almost gone, with large bony edges. If pain limits your daily life, a specialist "
                "can discuss a new knee joint with you.",
                "urgency": "soon",
                "key_facts": [
                    "How much it limits you matters more than the X-ray.",
                    "Most people have less pain after a knee replacement.",
                ],
                "next_steps": [
                    "See an orthopaedic specialist if pain limits daily life",
                    "Note how far you can walk and what wakes you at night",
                    "Keep the thigh muscles strong, also before an operation",
                ],
                "treatment_options": [
                    ("Exercise and pain relief", "Still the first step."),
                    ("Walking stick or brace", "Takes load off the knee."),
                    ("Knee replacement", "For pain that nothing else controls."),
                ],
                "questions": ["Am I ready for an operation?", "What can I do before one?", "What are the risks for me?"],
            },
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


CLOSE = "This result lies close to the line between the two answers, so read it as undecided."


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
            summary=f"{CLOSE} {condition['summary']}" if prediction.borderline else condition["summary"],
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
