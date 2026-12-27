# Teeth: model report

Marks teeth on an X-ray of the whole jaw that look like they need treatment.

Version `3e49457264`, yolo11s, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Dental OPG X-ray Dataset (Rahman et al. 2024)](https://doi.org/10.17632/c4hhrkxytw.4) |
| Who | 232 panoramic X-rays of whole jaws from three dental clinics in Dhaka, Bangladesh |
| Size | 230 images |
| Fingerprint | `b01169c0a257c0f9` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| The folder "Healthy Teeth" means that a jaw has some healthy teeth. Four out of five of those jaws also have a problem. | Left the folders alone and used the boxes that dentists drew around single teeth. | The model marks teeth instead of judging a jaw. |
| Decay, infection and broken teeth each have few examples. | All of them count as one kind, a tooth to check. | One clear question with enough examples. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 768 |
| batch | 5 |
| epochs | 90 |
| patience | 25 |

Boxes scoring 0.35 or more are shown.

## 4. Results

46 images held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.472 | 0.324 to 0.629 |
| Specificity (healthy cleared) | 0.800 | 0.500 to 1.000 |
| Box overlap (IoU) | 0.685 | 0.620 to 0.754 |
| False boxes per image | 0.239 | 0.130 to 0.391 |

Test images: 10 normal, 36 problem.

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Sensitivity (cases caught) | at least 0.75 | 0.472 | **failed** |
| Specificity (healthy cleared) | at least 0.6 | 0.800 | passed |
| Box overlap (IoU) | at least 0.5 | 0.685 | passed |

## 6. Limits

- 232 X-rays are very few. Its result on the 46 test X-rays is a rough estimate.
- It marks decay, infected roots, and broken or stuck teeth, but does not say which of them it is.
- Dentists look for early decay on small X-rays of a few teeth, which show more than a panoramic one.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@dental
```
