# Broken bone: model report

Marks breaks on X-rays of arms, legs, hips and shoulders.

Version `151dd6d2dc`, yolo11s, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [FracAtlas (Abedeen et al. 2023)](https://doi.org/10.1038/s41597-023-02432-4) |
| Who | X-rays of hands, legs, hips and shoulders from three hospitals in Bangladesh |
| Size | 1,475 images from 1,344 groups of near copies |
| Fingerprint | `b9841143f3ae8348` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Four out of five X-rays show no break. | Used 1,400 of the 3,366 clear ones. | Training takes half the time and still sees twice as many clear X-rays as broken ones. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 512 |
| batch | 10 |
| epochs | 45 |
| patience | 12 |

Boxes scoring 0.1 or more are shown.

## 4. Results

282 images held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.308 | 0.218 to 0.398 |
| Specificity (healthy cleared) | 0.947 | 0.914 to 0.978 |
| Box overlap (IoU) | 0.546 | 0.453 to 0.636 |
| False boxes per image | 0.121 | 0.074 to 0.170 |

Test images: 188 normal, 94 fracture.

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Sensitivity (cases caught) | at least 0.7 | 0.308 | **failed** |
| Specificity (healthy cleared) | at least 0.75 | 0.947 | passed |
| Box overlap (IoU) | at least 0.45 | 0.546 | passed |

## 6. Limits

- The data does not say which X-rays come from the same person, so the results may be somewhat too good.
- Hairline breaks are often missed. If it hurts and looks wrong, a clear result here means nothing.
- It has not seen the skull, the spine or the ribs.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@fracture
```
