# Pneumonia: model report

Checks a child's chest X-ray for pneumonia and says whether it looks more like a viral or a bacterial one.

Version `68b5c5175b`, convnext tiny, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Chest X-Ray Images (Kermany et al. 2018)](https://data.mendeley.com/datasets/rscbjbr9sj/2) |
| Who | chest X-rays of children aged one to five at one hospital in Guangzhou, China |
| Size | 5,824 pictures of 3,287 people |
| To be flagged | 73% of pictures |
| Fingerprint | `f569fe885b0f921e` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Clear lungs | no | 1144 | 231 |
| Viral pneumonia | yes | 1139 | 147 |
| Bacterial pneumonia | yes | 2115 | 240 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.9 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 4,398 pictures to learn from, 1,139 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 7% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.95 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Patient numbers start again in every folder. The same number appears with different illnesses. | Treated the folder as part of the number, and kept the makers' own test set. | The result can be compared with others who use this data. |
| File size and brightness alone say a lot about who is ill. | Put every picture on the same square and let evened-out light compete. The check is listed under the limits. | Part of the score may still come from how the X-rays were made. |

## 4. Model

8 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0087 | 0.999 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0088 | 0.999 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0109 | 0.999 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0123 | 0.998 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.05 | 0.0144 | 0.998 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0148 | 0.998 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0155 | 0.998 |
| usual | convnext_tiny | 320 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.0223 | 0.996 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0074 | 1.000 |
| usual | 0.0065 | 1.000 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.142 | 0.966 | 0.997 | 0.511 | 0.773 | 0.871 | 0.816 | 0.442 | 1.586 |
| usual (learn from the pictures as they are) | convnext_tiny, 320 px | 0.131 | 0.951 | 0.997 | 0.610 | 0.811 | 0.895 | 0.853 | 0.479 | 2.108 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick standard or usual.
- **Specificity** would pick usual.
- **ROC AUC** would pick standard.
- **Net benefit** would pick usual.
- **Calibration slope** would pick standard.
- **Expected / observed** would pick usual.
- **PR AUC** would pick standard.
- **Precision (PPV)** would pick usual.
- **NPV** would pick usual.
- **Log loss** would pick standard.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 320 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

618 pictures of 426 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.131 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.997 | 0.991 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.610 | 0.542 to 0.676 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.951 | 0.929 to 0.970 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.479 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 2.108 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.236 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.953 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.811 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.993 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.527 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.954 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.895 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.699 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.804 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.853 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 386 | 1 |
| Should not | 90 | 141 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 78% of pictures. ROC AUC averaged over kinds: 0.936.

| Kind | Test pictures | Flagged |
|---|---|---|
| Clear lungs | 231 | 39% |
| Viral pneumonia | 147 | 100% |
| Bacterial pneumonia | 240 | 100% |

Rows are the truth, columns the model's first guess:

|  | Clear lungs | Viral pneumonia | Bacterial pneumonia |
|---|---|---|---|
| **Clear lungs** | 144 | 79 | 8 |
| **Viral pneumonia** | 0 | 106 | 41 |
| **Bacterial pneumonia** | 1 | 4 | 235 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.951 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.997 | passed |
| Specificity (healthy cleared) | at least 0.7 | 0.610 | **failed** |
| Brier skill (0 is guessing) | at least 0.2 | 0.440 | passed |

## 7. Limits

- Every X-ray is of a child under six. It has not been tested on adults.
- The healthy children were chosen for the data, so other lung problems are missing and may be misread.
- File size and brightness alone tell ill from healthy with ROC AUC 0.95 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@pneumonia
```
