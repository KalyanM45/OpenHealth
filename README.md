# OpenHealth

A set of health tools around one realistic 3D body, with the pipeline that trains, tests, serves and watches its models.

| Tool | What it does | Where its facts come from |
|---|---|---|
| Disease detection | Finds signs of disease in a scan or test results, from head to toe | models trained here, on public datasets |
| Medicines | Shows a medicine's official label, by name or a photo of the pack | openFDA, RxNorm; the photo is read on your own server |
| Ask | Answers health questions and links the page each answer came from | MedlinePlus |
| Food | Lists which foods suit a condition, and why | USDA nutrient data, public nutrition limits |
| First aid | Step-by-step help for 21 emergencies, with a CPR beat; works when the server is down | public first-aid guidance |

> **Work in progress.** 4 of 50 conditions have a working model so far. Interfaces and data may change.

**For learning and research. It is not a medical device and does not replace a doctor.**

## Disease detection

For each condition one model is trained on the richest data available: video or a scan series first, then single
images, then clinical values. Scan models mark the finding on every slice and follow it through the scan.

### What works today

Measured on people the model had never seen. A model is only switched on if it passes the gates in `ml/params.yaml`.

| Condition | Input | Result | Status |
|---|---|---|---|
| Brain tumour | FLAIR MRI series | tumour marked in 24 of 25 patients, 89% of tumour slices, 98% of clear slices left alone | on |
| Coronary heart disease | clinical values | catches 89%, clears 65% (catches 80% of women, 91% of men) | on |
| Breast cancer cells | needle-sample measurements | catches 92%, clears over 99% | on |
| Diabetes | clinical values | catches 89%, clears 56% | on |
| Liver disease | blood tests | clears only 23% of healthy people | off, failed its gate |
| Parkinson's disease | voice measurements | ROC AUC 0.66 | off, failed its gate |

Another 44 conditions are listed in the app with the dataset they will be trained on. They have no model yet.

Known limits:

- Every patient in the brain data has a tumour, so false alarms on healthy people have **not** been measured.
- The clinical datasets are small and old, and each comes from one place or community. The app shows each model's limits.
- There are no user accounts. Do not put this on a public server with real patient data.

## How it fits together

```
ml/        DVC pipeline: download + checksum -> validate -> train -> evaluate -> MLflow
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
  `frontend/src/tools.ts`. Navigation, homepage and search follow from it.
- **Privacy.** Medicine names are sent to openFDA and RxNorm to find the label. Questions stay on the server unless
  `GEMINI_API_KEY` is set; then the question and the page found for it go to Google.
  Results and scans stay in one local folder, are deleted after 30 days (checked at start-up), or at once by the user.

## Run it

Models are not stored in git, so train them first (Python 3.13).

```bash
cd ml
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
dvc repro ingest train                                 # clinical models, about 2 minutes
python -m openhealth_ml.promote heart-disease diabetes breast-cancer

pip install -r requirements-vision.txt                 # scan models, NVIDIA GPU advised
dvc repro && python -m openhealth_ml.promote brain-tumor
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

CI runs all of these, builds the images and smoke-tests them. `train.yml` retrains and gates the clinical models when
the training code changes. Version tags publish the images to GHCR.

## Data

3D body: Browne K, Schlehlein H. [3D Reference Organ Set](https://doi.org/10.48539/HBM833.WZWN.425), Human Reference Atlas,
from the Visible Human Project (National Library of Medicine). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Simplified, merged and coloured for this app.
Health topics: [MedlinePlus](https://medlineplus.gov), National Library of Medicine, which does not endorse this project.
Foods: [USDA FoodData Central](https://fdc.nal.usda.gov), SR Legacy. Labels: [openFDA](https://open.fda.gov). Names: RxNorm.
Brain: [LGG MRI Segmentation](https://www.kaggle.com/datasets/mateuszbuda/lgg-mri-segmentation) (TCGA, Buda et al. 2019).
Clinical: UCI Heart Disease, Wisconsin Diagnostic Breast Cancer, Indian Liver Patient, Oxford Parkinson's, and Pima
Indians Diabetes (OpenML 37). Check each source's terms before using it for anything beyond learning.

## License

GNU GPL v3.0. See [LICENSE](LICENSE).

## Contact

Hema Kalyan Murapaka - [kalyanmurapaka274@gmail.com](mailto:kalyanmurapaka274@gmail.com)
