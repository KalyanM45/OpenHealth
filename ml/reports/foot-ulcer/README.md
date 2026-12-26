# Diabetic foot ulcer: model report

Tells an open foot wound from healthy skin.

Version `06e6478b53`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Diabetic Foot Ulcer patches (Alzubaidi et al. 2020)](https://doi.org/10.1007/s11042-019-07820-w) |
| Who | 713 different cut-outs of foot photos from a hospital in Nasiriyah, Iraq |
| Size | 713 pictures of 713 cut-outs |
| To be flagged | 66% of pictures |
| Fingerprint | `a93325f17a84b108` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy skin | no | 156 | 48 |
| Foot ulcer | yes | 307 | 95 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 2.0 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224 pixels. |
| Varying the pictures | yes | 463 pictures to learn from, 156 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 11% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.88 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Some folders mix in photos from other sources without a label. | Used only the two labelled folders of cut-outs. | 1,055 pictures with a clear answer. |
| 342 of those 1,055 are exact copies of another one. | Kept one of each. | 713 different pictures. Results quoted elsewhere usually include the copies. |

## 4. Model

6 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0000 | 1.000 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0007 | 1.000 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0016 | 1.000 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0082 | 0.999 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0098 | 0.999 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0113 | 0.999 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0004 | 1.000 |
| usual | 0.0000 | 1.000 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.006 | 1.000 | 1.000 | 0.979 | 0.990 | 0.995 | 0.993 | 0.657 | 1.003 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.007 | 1.000 | 1.000 | 0.979 | 0.990 | 0.995 | 0.993 | 0.657 | 0.757 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick standard.
- **Sensitivity (recall)** would pick standard or usual.
- **Specificity** would pick standard or usual.
- **ROC AUC** would pick standard or usual.
- **Net benefit** would pick standard or usual.
- **Calibration slope** would pick standard.
- **Expected / observed** would pick standard.
- **PR AUC** would pick standard or usual.
- **Precision (PPV)** would pick standard or usual.
- **NPV** would pick standard or usual.
- **Log loss** would pick standard.
- **F2** would pick standard or usual.
- **F1** would pick standard or usual.
- **MCC** would pick standard or usual.
- **Balanced accuracy** would pick standard or usual.
- **Accuracy** would pick standard or usual.

In use: convnext_tiny, 224 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

143 pictures of 143 cut-outs held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.007 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 1.000 | 1.000 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.979 | 0.929 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 1.000 | 0.999 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.657 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.757 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.011 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 1.000 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.990 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 1.000 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.097 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.998 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.995 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.984 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.990 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.993 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 95 | 0 |
| Should not | 1 | 47 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 99% of pictures. ROC AUC averaged over kinds: 1.000.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy skin | 48 | 2% |
| Foot ulcer | 95 | 100% |

Rows are the truth, columns the model's first guess:

|  | Healthy skin | Foot ulcer |
|---|---|---|
| **Healthy skin** | 47 | 1 |
| **Foot ulcer** | 0 | 95 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.95 | 1.000 | passed |
| Sensitivity (cases caught) | at least 0.9 | 1.000 | passed |
| Specificity (healthy cleared) | at least 0.85 | 0.979 | passed |
| Brier skill (0 is guessing) | at least 0.5 | 0.969 | passed |

## 7. Limits

- The data does not say which cut-outs come from one foot, so parts of the same foot can sit in training and test.
- It only tells an open wound from healthy skin. It says nothing about infection or blood flow.
- A photo of a whole foot will not work well. It needs a close view of one spot.
- File size and brightness alone tell ill from healthy with ROC AUC 0.88 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@foot-ulcer
```
