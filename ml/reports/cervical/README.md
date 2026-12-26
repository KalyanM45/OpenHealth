# Cervical smear: model report

Looks at one cell of a Pap smear for changes that can lead to cancer.

Version `fa10bf2774`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [SIPaKMeD (Plissiti et al. 2018)](https://doi.org/10.1109/ICIP.2018.8451588) |
| Who | 4,049 cells cut out of 966 microscope pictures of Pap smears |
| Size | 4,049 pictures of 966 microscope pictures |
| To be flagged | 40% of pictures |
| Fingerprint | `dd8cdaf7c47111fa` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Surface cell | no | 563 | 160 |
| Young cell | no | 522 | 140 |
| Metaplastic cell, harmless | no | 513 | 151 |
| Cell changed by HPV | yes | 548 | 142 |
| Abnormal cell | yes | 530 | 176 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.1 times as many pictures as the smallest. |
| Picture size | no | The originals are large enough for 128 pixels. |
| Varying the pictures | yes | 2,676 pictures to learn from, 513 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 14% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.80 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Several cells come from one microscope picture. | Kept all cells of a picture on one side. | The test shows new pictures, not new cells of a known one. |

## 4. Model

6 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0277 | 0.994 |
| usual | resnet18 | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0321 | 0.990 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0377 | 0.988 |
| usual | efficientnet_b0 | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0385 | 0.988 |
| usual | convnext_tiny | 128 | variation strong, learning rate 0.0001, weight decay 0.05, light evened out | 0.0425 | 0.988 |
| usual | convnext_tiny | 128 | variation strong, learning rate 0.0001, weight decay 0.01, light evened out | 0.0425 | 0.988 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0333 | 0.990 |
| usual | 0.0237 | 0.993 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 128 px | 0.010 | 0.999 | 0.984 | 0.985 | 0.978 | 0.981 | 0.984 | 0.398 | 1.621 |
| usual (learn from the pictures as they are) | convnext_tiny, 128 px | 0.008 | 0.999 | 0.987 | 0.991 | 0.987 | 0.987 | 0.990 | 0.403 | 1.337 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick usual.
- **Specificity** would pick usual.
- **ROC AUC** would pick standard.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick standard.
- **PR AUC** would pick standard.
- **Precision (PPV)** would pick usual.
- **NPV** would pick usual.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 128 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

769 pictures of 194 microscope pictures held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.008 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.987 | 0.974 to 0.997 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.991 | 0.982 to 0.998 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.999 | 0.998 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.403 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.337 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.014 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.999 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.987 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.991 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.037 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.987 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.987 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.979 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.989 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.990 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 314 | 4 |
| Should not | 4 | 447 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 98% of pictures. ROC AUC averaged over kinds: 0.998.

| Kind | Test pictures | Flagged |
|---|---|---|
| Surface cell | 160 | 0% |
| Young cell | 140 | 0% |
| Metaplastic cell, harmless | 151 | 3% |
| Cell changed by HPV | 142 | 97% |
| Abnormal cell | 176 | 100% |

Rows are the truth, columns the model's first guess:

|  | Surface cell | Young cell | Metaplastic cell, harmless | Cell changed by HPV | Abnormal cell |
|---|---|---|---|---|---|
| **Surface cell** | 155 | 0 | 5 | 0 | 0 |
| **Young cell** | 0 | 140 | 0 | 0 | 0 |
| **Metaplastic cell, harmless** | 0 | 0 | 147 | 3 | 1 |
| **Cell changed by HPV** | 0 | 0 | 4 | 136 | 2 |
| **Abnormal cell** | 0 | 0 | 0 | 3 | 173 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.95 | 0.999 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.987 | passed |
| Specificity (healthy cleared) | at least 0.85 | 0.991 | passed |
| Brier skill (0 is guessing) | at least 0.5 | 0.966 | passed |

## 7. Limits

- It reads one cut-out cell at a time. A Pap smear holds thousands of them.
- Cells from one microscope picture are kept together, but the data does not say which pictures come from one woman.
- The cells are small pictures of 66 pixels. Sharper ones look different to it.
- File size and brightness alone tell ill from healthy with ROC AUC 0.80 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@cervical
```
