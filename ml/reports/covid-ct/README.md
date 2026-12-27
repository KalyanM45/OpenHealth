# COVID-19 changes: model report

Marks hazy areas like those of COVID-19 on each slice of a chest CT and follows them through the scan.

Version `72936cc4ed`, yolo11s, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [MosMedData, chest CT with COVID-19 related findings (Morozov et al. 2020)](https://www.kaggle.com/api/v1/datasets/download/mathurinache/mosmeddata-chest-ct-scans-with-covid19) |
| Who | 99 people examined in Moscow in spring 2020, 50 with changes from COVID-19 outlined and 49 with clear lungs, chest CT |
| Size | 4,142 images from 99 people |
| Fingerprint | `76dd48eedb1d48f8` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Of 1,110 people, only 50 have the changes outlined, and a public copy of the data lacks the healthy ones. | Took those 50 and 49 people with clear lungs from the complete archive, 1 GB of 11. | False alarms on clear lungs are measured. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 416 |
| batch | 12 |
| epochs | 60 |
| patience | 15 |

Boxes scoring 0.2 or more are shown.

## 4. Results

24 patients held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.654 | 0.428 to 0.843 |
| Specificity (healthy cleared) | 0.978 | 0.951 to 0.997 |
| Box overlap (IoU) | 0.552 | 0.495 to 0.635 |
| Slices marked in the right place | 0.344 | 0.211 to 0.485 |
| Healthy scans without any mark | 0.917 | 0.714 to 1.000 |
| Patients whose finding was marked | 0.917 | 0.727 to 1.000 |
| False findings per scan | 0.292 | 0.000 to 0.750 |

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Patients whose finding was marked | at least 0.8 | 0.917 | passed |
| Sensitivity (cases caught) | at least 0.6 | 0.654 | passed |
| Specificity (healthy cleared) | at least 0.75 | 0.978 | passed |
| Box overlap (IoU) | at least 0.45 | 0.552 | passed |
| Healthy scans without any mark | at least 0.6 | 0.917 | passed |
| False findings per scan | at most 3.0 | 0.292 | passed |

## 6. Limits

- The people with COVID-19 all had mild changes, on less than a quarter of the lungs. Severe cases are untested.
- Other lung infections look much the same. It cannot tell them apart.
- 99 people are few. The results are a rough estimate.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@covid-ct
```
