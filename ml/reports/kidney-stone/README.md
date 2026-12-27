# Kidney stone, cyst or tumour: model report

Looks at one CT slice of the kidneys for stones, cysts and tumours.

Version `e5bfe3cb2b`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [CT Kidney Dataset (Islam et al. 2022)](https://doi.org/10.1038/s41598-022-15634-4) |
| Who | 12,446 CT slices from several hospitals in Dhaka, Bangladesh |
| Size | 11,929 pictures of 82 blocks of neighbouring slices |
| To be flagged | 58% of pictures |
| Fingerprint | `9159ca4ddd2618c9` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy kidneys | no | 3439 | 957 |
| Cyst | yes | 2200 | 649 |
| Kidney stone | yes | 513 | 211 |
| Tumour | yes | 1647 | 414 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 6.7 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 7,799 pictures to learn from, 513 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 6% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.78 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Neighbouring files are neighbouring slices of one person, 99.9% alike. Random splits explain the near-perfect results others report. | Slices are kept together in blocks, and blocks that share a slice become one. | The result is lower than what others publish, and closer to the truth. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0130 | 0.999 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0232 | 0.996 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0252 | 0.997 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0266 | 0.996 |
| weights | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0298 | 0.994 |
| weights | resnet18 | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0382 | 0.990 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0449 | 0.985 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0495 | 0.977 |
| weights | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0499 | 0.982 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0521 | 0.974 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0626 | 0.971 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0668 | 0.968 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0395 | 0.991 |
| usual | 0.0108 | 0.999 |
| weights | 0.0376 | 0.995 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.132 | 0.965 | 0.976 | 0.657 | 0.791 | 0.874 | 0.839 | 0.410 | 0.569 |
| usual (learn from the pictures as they are) | convnext_tiny, 320 px | 0.011 | 0.992 | 0.995 | 0.977 | 0.983 | 0.989 | 0.987 | 0.558 | 0.912 |
| weights (mistakes on rare kinds count more) | resnet18, 320 px | 0.065 | 0.995 | 0.997 | 0.773 | 0.854 | 0.920 | 0.901 | 0.472 | 1.003 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick weights.
- **Specificity** would pick usual.
- **ROC AUC** would pick weights.
- **Net benefit** would pick usual.
- **Calibration slope** would pick weights.
- **Expected / observed** would pick usual.
- **PR AUC** would pick weights.
- **Precision (PPV)** would pick usual.
- **NPV** would pick weights.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 320 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

2,231 pictures of 17 blocks of neighbouring slices held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.011 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.995 | 0.983 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.977 | 0.943 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.992 | 0.974 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.558 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.912 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.039 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.989 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.983 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.993 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.074 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.992 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.989 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.974 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.986 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.987 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 1267 | 7 |
| Should not | 22 | 935 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 98% of pictures. ROC AUC averaged over kinds: 0.995.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy kidneys | 957 | 2% |
| Cyst | 649 | 100% |
| Kidney stone | 211 | 100% |
| Tumour | 414 | 98% |

Rows are the truth, columns the model's first guess:

|  | Healthy kidneys | Cyst | Kidney stone | Tumour |
|---|---|---|---|---|
| **Healthy kidneys** | 936 | 0 | 0 | 21 |
| **Cyst** | 0 | 644 | 4 | 1 |
| **Kidney stone** | 0 | 7 | 204 | 0 |
| **Tumour** | 7 | 9 | 0 | 398 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.992 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.995 | passed |
| Specificity (healthy cleared) | at least 0.7 | 0.977 | passed |
| Brier skill (0 is guessing) | at least 0.3 | 0.954 | passed |

## 7. Limits

- The data does not name patients. Neighbouring slices were kept together, but some people may still be on both sides.
- It reads single slices. A small stone on another slice is missed.
- Published results near 100% come from splitting neighbouring slices at random.
- File size and brightness alone tell ill from healthy with ROC AUC 0.78 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@kidney-stone
```
