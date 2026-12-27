# OpenHealth

A set of health tools around one realistic 3D body, with the pipeline that trains, tests, serves and watches its models.

| Tool | What it does | Where its facts come from |
|---|---|---|
| Disease detection | Finds signs of disease in a scan or test results, from head to toe | models trained here, on public datasets |
| Medicines | Shows a medicine's official label, by name or a photo of the pack | openFDA, RxNorm; the photo is read on your own server |
| Ask | A conversation about health, with pictures. A multimodal language model answers from the page it links | MedlinePlus; Nemotron at NVIDIA, or a model on your own computer |
| Food | Lists which foods suit one or more conditions together, without what someone does not eat, and suggests meals | USDA nutrient data, public nutrition limits |
| First aid | Step-by-step help for 22 emergencies, found by everyday words, with a CPR beat and separate steps for babies; works when the server is down | public first-aid guidance |

> **Work in progress.** 50 conditions are listed, and [about half](#what-works-today) have a working model so far. Interfaces and data may change.

**For learning and research. It is not a medical device and does not replace a doctor.**

## Chat

The same conversation is in Ask and beside every check, result, medicine label, food guide and first-aid guide.

1. Fixed rules look for an emergency or a crisis first. No model decides that, and a crisis never reaches one.
2. The app gathers the facts: the result with its marked picture and tested accuracy, the label, the food lists or the steps, and
   the MedlinePlus page that fits.
3. With `OPENHEALTH_WEB_SEARCH_KEY` set, the model may search the web when a question needs something current. It writes the search words
   itself, without personal details, and the app links the pages it used. First aid never waits for a search.
4. The language model explains those facts. It does not diagnose, give doses or overrule the detection model.

| Model | How | What leaves the computer |
|---|---|---|
| [Nemotron 3.5 Super VL](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b) | `NVIDIA_API_KEY` in `backend/.env` | question, conversation, facts and pictures go to NVIDIA |
| Gemma 3 4B in [Ollama](https://ollama.com) | `ollama pull gemma3:4b` | nothing |
| none | | nothing; Ask shows the MedlinePlus page itself |

The first one that is ready answers, the next takes over when it fails. The app shows who answered. NVIDIA's free trial is for testing, and
its [terms](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf) forbid health data
about identifiable people, so use it with the example scans. Web search runs at [Ollama](https://docs.ollama.com/capabilities/web-search) and
receives only the search words. Conversations are not stored or logged.

## Disease detection

For each condition one model is trained on the richest data available: video or a scan series first, then single
images, then clinical values. Scan models mark the finding on every slice and follow it through the scan.

### What works today

Measured on people the model had never seen, or on new pictures where the data does not name people. A model is only switched on if it
passes the gates in `ml/params.yaml`. "Ill, found" means the finding was marked in the right place for models that draw boxes.

<!-- results: written by openhealth_ml.report index -->

33 conditions have a working model. 10 more were trained and stay off.

| Condition | Ill, found | Healthy, cleared | In the app |
|---|---|---|---|
| [Brain tumour](ml/reports/brain-tumor/README.md) | 89% | 98% | on |
| [Multiple sclerosis](ml/reports/multiple-sclerosis/README.md) | 67% | 99% | on |
| [Stroke risk](ml/reports/stroke-risk/README.md) | 92% | 52% | on |
| [Seizure in a brain recording](ml/reports/epilepsy/README.md) | 97% | 100% | on |
| [Parkinson's disease](ml/reports/parkinsons/README.md) | 88% | 52% | on |
| [Diabetic eye disease](ml/reports/retina/README.md) | 99% | 99% | on |
| [Sore throat](ml/reports/sore-throat/README.md) | 100% | 93% | on |
| [Thyroid nodule](ml/reports/thyroid-nodule/README.md) | 94% | 81% | on |
| [Underactive thyroid](ml/reports/thyroid-function/README.md) | 98% | over 99% | on |
| [COVID-19 changes](ml/reports/covid-ct/README.md) | 65% | 98% | on |
| [Tuberculosis](ml/reports/tuberculosis/README.md) | 90% | 95% | on |
| [Coronary heart disease](ml/reports/heart-disease/README.md) | 89% | 65% | on |
| [Heart rhythm](ml/reports/arrhythmia/README.md) | 86% | 98% | on |
| [Breast cancer cells](ml/reports/breast-cancer/README.md) | 95% | 99% | on |
| [Hepatitis C](ml/reports/hepatitis-c/README.md) | 91% | 99% | on |
| [Diabetes](ml/reports/diabetes/README.md) | 89% | 56% | on |
| [Kidney stone, cyst or tumour](ml/reports/kidney-stone/README.md) | 99% | 98% | on |
| [Chronic kidney disease](ml/reports/kidney-disease/README.md) | 99% | 99% | on |
| [Spine conditions](ml/reports/spine/README.md) | 90% | 76% | on |
| [Bowel polyp](ml/reports/bowel-polyp/README.md) | 92% | 97% | on |
| [Appendicitis in children](ml/reports/appendicitis/README.md) | 89% | 44% | on |
| [Polycystic ovaries](ml/reports/pcos/README.md) | 90% | 62% | on |
| [Baby's heartbeat before birth](ml/reports/fetal-health/README.md) | 91% | 85% | on |
| [Pregnancy risk](ml/reports/maternal-risk/README.md) | 86% | 83% | on |
| [Cervical smear](ml/reports/cervical/README.md) | 99% | 99% | on |
| [Malaria](ml/reports/malaria/README.md) | 97% | 96% | on |
| [Leukaemia](ml/reports/leukaemia/README.md) | 99% | 81% | on |
| [Sickle cell](ml/reports/sickle-cell/README.md) | 93% | 93% | on |
| [Sepsis in intensive care](ml/reports/sepsis/README.md) | 90% | 35% | on |
| [Skin cancer](ml/reports/skin/README.md) | 93% | 80% | on |
| [Knee arthritis](ml/reports/knee-arthritis/README.md) | 93% | 84% | on |
| [Diabetic foot ulcer](ml/reports/foot-ulcer/README.md) | 100% | 98% | on |
| [Nail disease](ml/reports/nails/README.md) | over 99% | 96% | on |
| [Brain bleed](ml/reports/brain-bleed/README.md) | 16% | over 99% | off, missed its limit for patients found, sensitivity |
| [Anaemia](ml/reports/anaemia/README.md) | 50% | 78% | off, missed its limit for ROC AUC, sensitivity, brier skill |
| [Ear infection](ml/reports/ear-infection/README.md) | 84% | 82% | off, missed its limit for sensitivity |
| [Teeth](ml/reports/dental/README.md) | 47% | 80% | off, missed its limit for sensitivity |
| [Pneumonia](ml/reports/pneumonia/README.md) | over 99% | 61% | off, missed its limit for specificity |
| [Breast lump](ml/reports/breast-lump/README.md) | 76% | 96% | off, missed its limit for malignant caught |
| [Liver tumour](ml/reports/liver-tumour/README.md) | 75% | over 99% | off, missed its limit for patients found |
| [Liver disease](ml/reports/liver-disease/README.md) | 92% | 20% | off, missed its limit for specificity |
| [Mpox](ml/reports/mpox/README.md) | 100% | 23% | off, missed its limit for specificity |
| [Broken bone](ml/reports/fracture/README.md) | 31% | 95% | off, missed its limit for sensitivity |

<!-- end of results -->

Every model has a [report](ml/reports/README.md): its data, what the exploration showed, what was decided, all measures and
its limits. [How the models are made](ml/README.md) explains the pipeline,
[the playbook](ml/reports/playbook/README.md) shows what works for skewed, uneven or small data, and [project decisions](docs/DECISIONS.md) the choices.

The other conditions are listed in the app as planned.

Known limits:

- Every patient in the brain data has a tumour, so false alarms on healthy people have **not** been measured.
- A photo or scan unlike the training pictures is refused. The checks for feet and nails still accept some other medical photos.
- Results close to 100% come from tidy public sets. Expect less with other cameras, laboratories and people.
- The clinical datasets are small and old, and each comes from one place or community. Each report lists its model's limits.
- There are no user accounts. Do not put this on a public server with real patient data.

## How it fits together

```
ml/        DVC pipeline: download + checksum -> validate -> explore -> train -> evaluate -> report, runs in MLflow
             | promote (quality gates, no regression against the served model)
Artifacts/registry/<condition>/<version>   model + manifest, champion.json points at the served version
             | picked up without a restart
backend/   FastAPI: job queue, scikit-learn / ONNX Runtime, box tracking, reports, SQLite, monitoring
             |
frontend/  React + three.js: 3D body, tools, scan viewer, results, accuracy page
```

- **Honest evaluation.** Clinical models use nested cross-validation, and repeated recordings of a person stay in one fold.
  Scans are split by patient, and tested through the same ONNX runtime and tracker the API uses.
- **Safe releases.** Gates block weak models. Versions are named by content. Rollback is one command.
- **Monitoring.** Input drift (PSI, after 100 checks), flag rate, speed, and agreement with diagnoses that users
  confirm. Shown in the app and at `/metrics`, with alert rules in `monitoring/`.
- **Reports.** Written from built-in notes. With `GEMINI_API_KEY` set, results are sent to Google to write them instead.
- **Code layout.** Routes only translate HTTP. Work happens in service classes (`MedicineService`, `AskService`, `AnalysisService`,
  ...) that receive what they depend on from one container, and share interfaces such as `Detector` and `InsightProvider`.
  The pipeline follows the same pattern: `DatasetIngestor`, `ClinicalTrainer`, `ScanPipeline`, `QualityGates`, `ReleaseManager`.
- **Logs.** Console plus rotating JSON files in `backend/logs` and `ml/logs`. API entries carry a request id, also returned as
  `X-Request-ID`. Questions and medicine names are never logged.
- **Adding a tool.** One service in `backend/app/tools`, its routes in `backend/app/api/routes`, one page, and one entry in
  `frontend/src/tools.ts`. Navigation and homepage follow from it.
- **Privacy.** Medicine names are sent to openFDA and RxNorm to find the label. Chats stay on the computer unless
  `NVIDIA_API_KEY` is set (see [Chat](#chat)).
  Results and scans stay in one local folder, are deleted after 30 days (checked at start-up), or at once by the user.

## Run it

Models are not stored in git, so train them first (Python 3.13).

```bash
cd ml
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
(cd .. && dvc init)                                   # once
dvc repro report                                       # clinical models with their reports, about 5 minutes
python -m openhealth_ml.promote heart-disease diabetes breast-cancer spine hepatitis-c thyroid-function

pip install -r requirements-vision.txt                 # scan models, NVIDIA GPU advised
dvc repro && python -m openhealth_ml.promote brain-tumor bowel-polyp
```

Then start the app:

```bash
cd backend && pip install -r requirements-dev.txt && pip install --no-deps -r requirements-ocr.txt
uvicorn app.main:app --reload    # http://localhost:8000/docs
cd frontend && npm install && npm run dev                                             # http://localhost:5173
```

Or with Docker: `docker compose up --build`, then http://localhost:8080. Add `--profile monitoring` for Prometheus.

## Everyday commands

| | |
|---|---|
| Compare runs | `cd ml && mlflow ui --backend-store-uri sqlite:///mlflow.db` |
| Roll back a model | `cd ml && python -m openhealth_ml.promote --rollback brain-tumor` |
| Refresh topics, foods, names | `cd backend && python scripts/build_data.py` |
| Rebuild the 3D body | see `frontend/scripts/anatomy/build.mjs` |
| Backend checks | `cd backend && ruff check app tests scripts && pytest` |
| ML checks | `cd ml && ruff check . && pytest` |
| Frontend checks | `cd frontend && npm run lint && npm run typecheck && npm test && npm run build` |

## Data

3D body: Browne K, Schlehlein H. [3D Reference Organ Set](https://doi.org/10.48539/HBM833.WZWN.425), Human Reference Atlas,
from the Visible Human Project (National Library of Medicine). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Simplified, merged and coloured for this app.
Health topics: [MedlinePlus](https://medlineplus.gov), National Library of Medicine, which does not endorse this project.
Foods: [USDA FoodData Central](https://fdc.nal.usda.gov), SR Legacy. Labels: [openFDA](https://open.fda.gov). Names: RxNorm.
Brain: [LGG MRI Segmentation](https://www.kaggle.com/datasets/mateuszbuda/lgg-mri-segmentation) (TCGA, Buda et al. 2019).
Bowel: [Kvasir-SEG, Kvasir](https://datasets.simula.no/kvasir-seg/) and [HyperKvasir](https://github.com/simula/hyper-kvasir)
(Simula Research Laboratory), for research and education only; commercial use needs their permission.
Breast ultrasound: [BUSI](https://www.kaggle.com/datasets/aryashah2k/breast-ultrasound-images-dataset) (Al-Dhabyani et al. 2020).
Knee: [knee X-rays graded by severity](https://data.mendeley.com/datasets/56rmx5bjcr/1) (Chen 2018, from the Osteoarthritis Initiative).
Chest: [labelled chest X-rays](https://data.mendeley.com/datasets/rscbjbr9sj/2) (Kermany et al. 2018).
Malaria: [cell images](https://lhncbc.nlm.nih.gov/LHC-research/LHC-projects/image-processing/malaria-datasheet.html), National Library of Medicine.
Skin: [HAM10000](https://doi.org/10.7910/DVN/DBW86T) (Tschandl et al. 2018), CC BY-NC 4.0, not for commercial use.
Clinical, from the UCI repository: Vertebral Column, HCV data, Thyroid Disease, Heart Disease, Wisconsin Diagnostic Breast Cancer, Indian Liver Patient, Oxford Parkinson's, and Pima
Indians Diabetes (OpenML 37). Check each source's terms before using it for anything beyond learning.

## License

GNU GPL v3.0. See [LICENSE](LICENSE).

## Contact

Hema Kalyan Murapaka - [kalyanmurapaka274@gmail.com](mailto:kalyanmurapaka274@gmail.com)
