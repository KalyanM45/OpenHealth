# Brain bleed: model report

Marks suspected bleeding on each slice of a head CT and follows it through the scan.

Version `1b4d5a74fd`, yolo11s, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [CT Images for Intracranial Hemorrhage (Hssayeni et al. 2020)](https://www.kaggle.com/api/v1/datasets/download/vbookshelf/computed-tomography-ct-images) |
| Who | 82 people with a head injury at one hospital in Hilla, Iraq, 36 of them with bleeding, head CT |
| Size | 2,501 images from 82 people |
| Fingerprint | `c4054755fd7f67c3` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Unlike the tumour scans, more than half of these people have nothing to find. | Gave training, validation and test the same share of people with bleeding, and count healthy scans left without any mark. | The first scan model here with a measured rate of false alarms on people without the illness. |
| Many bleeds are thin and small. | Trained on larger pictures (416 instead of 256 pixels). | Thin bleeds stay several pixels wide. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 416 |
| batch | 12 |
| epochs | 60 |
| patience | 15 |

Boxes scoring 0.15 or more are shown.

## 4. Results

24 patients held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.157 | 0.000 to 0.416 |
| Specificity (healthy cleared) | 0.998 | 0.995 to 1.000 |
| Box overlap (IoU) | 0.513 | 0.000 to 0.556 |
| Slices marked in the right place | 0.077 | 0.000 to 0.252 |
| Healthy scans without any mark | 1.000 | 1.000 to 1.000 |
| Patients whose finding was marked | 0.182 | 0.000 to 0.445 |
| False findings per scan | 0.042 | 0.000 to 0.125 |

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Patients whose finding was marked | at least 0.75 | 0.182 | **failed** |
| Sensitivity (cases caught) | at least 0.6 | 0.157 | **failed** |
| Specificity (healthy cleared) | at least 0.85 | 0.998 | passed |
| Box overlap (IoU) | at least 0.5 | 0.513 | passed |
| Healthy scans without any mark | at least 0.6 | 1.000 | passed |
| False findings per scan | at most 1.0 | 0.042 | passed |

## 6. Limits

- 82 people are few, and only about a dozen of those with bleeding are in the test. The results are a rough estimate.
- All of them had a head injury. Bleeding from other causes, such as a stroke, has not been tested.
- It needs the brain view of the CT. Other views, and scans with contrast, are untested.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@brain-bleed
```
