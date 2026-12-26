# Breast lump: model report

Marks lumps on a breast ultrasound and says whether each looks more like a harmless or a cancerous one.

Version `cfd7313e26`, yolo11s, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Breast Ultrasound Images, BUSI (Al-Dhabyani et al. 2020)](https://www.kaggle.com/datasets/aryashah2k/breast-ultrasound-images-dataset) |
| Who | ultrasound images from 600 women aged 25 to 75 at one hospital in Cairo |
| Size | 762 images from 606 groups of near copies |
| Fingerprint | `7fffc86a517934da` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| The collection has many near copies, a few of them with contradictory labels. | Grouped copies into one split and dropped the contradictory ones. | 762 images in 606 groups remain. |
| The cut-off for "malignant" was set on validation images to catch 90%, but caught far fewer in the test. | Left it. Changing it after seeing the test would make the test worthless. | The model fails its gate and stays off. A next version needs more malignant examples, not another cut-off. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 416 |
| batch | 12 |
| epochs | 80 |
| patience | 20 |

Boxes scoring 0.5 or more are shown.

## 4. Results

145 images held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.758 | 0.685 to 0.832 |
| Specificity (healthy cleared) | 0.960 | 0.857 to 1.000 |
| Box overlap (IoU) | 0.790 | 0.759 to 0.820 |
| False boxes per image | 0.055 | 0.021 to 0.097 |
| Malignant lumps called malignant | 0.615 | 0.472 to 0.757 |
| Benign lumps not called malignant | 1.000 | 1.000 to 1.000 |

Test images: 25 normal, 81 benign, 39 malignant.

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Sensitivity (cases caught) | at least 0.75 | 0.758 | passed |
| Specificity (healthy cleared) | at least 0.75 | 0.960 | passed |
| Box overlap (IoU) | at least 0.55 | 0.790 | passed |
| Malignant lumps called malignant | at least 0.8 | 0.615 | **failed** |

## 6. Limits

- Reviewers of this data found copied images, some with contradictory labels, and some that do not show the breast. Copies that disagree were left out here; other errors remain.
- Many lumps in the data carry measuring marks drawn by the operator, which can give a lump away. Expect worse results on images without them.
- The data does not say which images come from the same person, so the results may be somewhat too good.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@breast-lump
```
