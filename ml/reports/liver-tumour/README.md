# Liver tumour: model report

Marks suspected tumours in the liver on each slice of a CT and follows them through the scan.

Version `245a5b068b`, yolo11s, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [LiTS, Liver Tumor Segmentation Benchmark (Bilic et al. 2017), as slices](https://www.kaggle.com/api/v1/datasets/download/soumiksarkar46/liver-tumor-segmentation-slices) |
| Who | People from several hospitals, 13 of them without liver tumours, abdominal CT with contrast |
| Size | 7,280 images from 104 people |
| Fingerprint | `a61c2a13aa931adc` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| 131 people make 58,638 slices, and neighbouring slices are nearly the same. | Took up to 70 slices per person, spread evenly over the scan. | Training is several times faster and no person counts more than another. |
| Many people have no tumour larger than a few pixels in the slices used. A first version counted them as healthy. | Kept the 13 people listed as free of tumours as the healthy ones, and left out everyone whose tumours are too small to tell from errors of the outline. | Healthy means healthy in the test. |
| The slices lie on their side, and some are also upside down. | Turned them upright, and trained with copies flipped top to bottom. | It fits scans the way viewers show them. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 512 |
| batch | 8 |
| epochs | 40 |
| patience | 10 |

Boxes scoring 0.15 or more are shown.

## 4. Results

24 patients held out of training and threshold setting.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.752 | 0.611 to 0.841 |
| Specificity (healthy cleared) | 0.999 | 0.996 to 1.000 |
| Box overlap (IoU) | 0.650 | 0.615 to 0.708 |
| Slices marked in the right place | 0.549 | 0.428 to 0.673 |
| Healthy scans without any mark | 1.000 | 1.000 to 1.000 |
| Patients whose finding was marked | 0.714 | 0.500 to 0.905 |
| False findings per scan | 0.375 | 0.125 to 0.667 |

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Patients whose finding was marked | at least 0.8 | 0.714 | **failed** |
| Sensitivity (cases caught) | at least 0.6 | 0.752 | passed |
| Specificity (healthy cleared) | at least 0.8 | 0.999 | passed |
| Box overlap (IoU) | at least 0.5 | 0.650 | passed |
| False findings per scan | at most 3.0 | 0.375 | passed |

## 6. Limits

- Only 13 people without a tumour are in the data, so how often it marks a healthy liver is a rough estimate.
- People whose tumours are only a few pixels wide were left out. It will miss tumours that small.
- It does not tell a cancer from a harmless lump, and it marks tumours that started elsewhere in the same way.
- It needs a CT with contrast. Other scans are untested.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@liver-tumour
```
