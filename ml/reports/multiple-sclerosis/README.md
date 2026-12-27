# Multiple sclerosis: model report

Marks bright spots that look like multiple sclerosis on each slice of a brain MRI.

Version `c9aaa1be62`, yolo11s, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Brain MRI of Multiple Sclerosis with Lesion Segmentation (M Muslim et al. 2022)](https://www.kaggle.com/api/v1/datasets/download/orvile/multiple-sclerosis-brain-mri-lesion-segmentation) |
| Who | 60 people with multiple sclerosis from 20 hospitals and clinics in Iraq, FLAIR brain MRI |
| Size | 1,451 images from 60 people |
| Fingerprint | `da8b9d10b0b653ec` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Each person has many small spots, and everyone in the data is ill. | Used larger pictures, kept spots from 12 pixels up and allowed up to three false marks per scan. | Small spots stay visible. False alarms on healthy people remain unmeasured, and the report says so. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 384 |
| batch | 14 |
| epochs | 60 |
| patience | 15 |

Boxes scoring 0.4 or more are shown.

## 4. Results

12 patients held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.673 | 0.566 to 0.778 |
| Specificity (healthy cleared) | 0.993 | 0.979 to 1.000 |
| Box overlap (IoU) | 0.553 | 0.505 to 0.593 |
| Slices marked in the right place | 0.219 | 0.152 to 0.291 |
| Patients whose finding was marked | 1.000 | 1.000 to 1.000 |
| False findings per scan | 0.083 | 0.000 to 0.250 |

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Patients whose finding was marked | at least 0.9 | 1.000 | passed |
| Sensitivity (cases caught) | at least 0.65 | 0.673 | passed |
| Specificity (healthy cleared) | at least 0.7 | 0.993 | passed |
| Box overlap (IoU) | at least 0.5 | 0.553 | passed |
| False findings per scan | at most 3.0 | 0.083 | passed |

## 6. Limits

- Everyone in the data has multiple sclerosis. How often it marks a healthy brain has not been measured.
- Bright spots also come from age, migraine and high blood pressure. It cannot tell them apart.
- 60 people are few, and only 12 of them are in the test. The results are a rough estimate.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@multiple-sclerosis
```
