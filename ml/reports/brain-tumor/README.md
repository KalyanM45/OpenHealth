# Brain tumour: model report

Marks suspected tumour on each slice of a brain MRI and follows it through the scan.

Version `c30337e76a`, yolo11s, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [LGG MRI Segmentation (TCGA, Buda et al. 2019)](https://www.kaggle.com/api/v1/datasets/download/mateuszbuda/lgg-mri-segmentation) |
| Who | 110 patients with lower-grade glioma from five US hospitals, FLAIR brain MRI |
| Size | 3,929 images from 110 people |
| Fingerprint | `cac105de01272f0c` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Neighbouring slices of one scan are almost identical. | Split by patient, and followed the tumour through the slices instead of judging each one alone. | 25 patients the model never saw make up the test. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 256 |
| batch | 32 |
| epochs | 60 |
| patience | 15 |

Boxes scoring 0.2 or more are shown.

## 4. Results

25 patients held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.890 | 0.819 to 0.942 |
| Specificity (healthy cleared) | 0.978 | 0.958 to 0.995 |
| Box overlap (IoU) | 0.750 | 0.716 to 0.784 |
| Tumour slices marked in the right place | 0.799 | 0.717 to 0.866 |
| Patients whose tumour was found | 0.960 | 0.880 to 1.000 |
| False findings per scan | 0.360 | 0.120 to 0.640 |

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Patients whose tumour was found | at least 0.85 | 0.960 | passed |
| Sensitivity (cases caught) | at least 0.75 | 0.890 | passed |
| Specificity (healthy cleared) | at least 0.85 | 0.978 | passed |
| Box overlap (IoU) | at least 0.55 | 0.750 | passed |
| False findings per scan | at most 1.0 | 0.360 | passed |

## 6. Limits

- Every patient in the data has a tumour. How often it raises a false alarm on a healthy person has not been measured.
- It has only seen lower-grade glioma on FLAIR MRI. Other tumour types, other sequences and CT are untested.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@brain-tumor
```
