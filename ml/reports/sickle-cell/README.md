# Sickle cell: model report

Looks for sickle-shaped cells in a blood smear.

Version `0d6ae649b2`, resnet18, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Sickle Cell Disease Dataset (Tushabe et al. 2024)](https://www.kaggle.com/datasets/florencetushabe/sickle-cell-disease-dataset) |
| Who | 569 blood smears seen through a microscope, from hospitals in eastern Uganda |
| Size | 567 pictures of 561 slides |
| To be flagged | 74% of pictures |
| Fingerprint | `60741ca646c0c0f0` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| No sickle cells | no | 93 | 29 |
| Sickle cells | yes | 274 | 84 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 2.9 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 367 pictures to learn from, 93 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 5% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.79 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Half of the pictures of ill people are the other half with arrows drawn on them. | Used the pictures without arrows only. | The model cannot learn to look for arrows. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0503 | 0.943 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0511 | 0.984 |
| usual | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0514 | 0.942 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0529 | 0.963 |
| weights | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0545 | 0.958 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0576 | 0.963 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0580 | 0.955 |
| weights | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0580 | 0.957 |
| usual | resnet18 | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0609 | 0.959 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0752 | 0.914 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0767 | 0.905 |
| weights | resnet18 | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0860 | 0.920 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0681 | 0.923 |
| usual | 0.0545 | 0.940 |
| weights | 0.0709 | 0.966 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.054 | 0.980 | 0.941 | 0.862 | 0.952 | 0.946 | 0.920 | 0.664 | 1.100 |
| usual (learn from the pictures as they are) | resnet18, 320 px | 0.056 | 0.980 | 0.929 | 0.931 | 0.975 | 0.951 | 0.929 | 0.673 | 0.983 |
| weights (mistakes on rare kinds count more) | resnet18, 224 px | 0.060 | 0.977 | 0.905 | 0.931 | 0.974 | 0.938 | 0.911 | 0.655 | 1.039 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick standard.
- **Sensitivity (recall)** would pick standard.
- **Specificity** would pick usual or weights.
- **ROC AUC** would pick standard or usual.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick usual.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick usual.
- **NPV** would pick standard.
- **Log loss** would pick standard.
- **F2** would pick standard.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: resnet18, 320 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

113 pictures of 112 slides held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.056 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.929 | 0.871 to 0.977 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.931 | 0.826 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.980 | 0.958 to 0.995 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.673 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.983 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.931 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.993 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.975 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.818 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.197 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.938 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.951 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.826 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.930 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.929 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 78 | 6 |
| Should not | 2 | 27 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 93% of pictures. ROC AUC averaged over kinds: 0.980.

| Kind | Test pictures | Flagged |
|---|---|---|
| No sickle cells | 29 | 7% |
| Sickle cells | 84 | 93% |

Rows are the truth, columns the model's first guess:

|  | No sickle cells | Sickle cells |
|---|---|---|
| **No sickle cells** | 27 | 2 |
| **Sickle cells** | 6 | 78 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.980 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.929 | passed |
| Specificity (healthy cleared) | at least 0.7 | 0.931 | passed |
| Brier skill (0 is guessing) | at least 0.2 | 0.704 | passed |

## 7. Limits

- The slides of ill people were stained in more ways than the others, and the model may have learned some of that.
- It cannot tell sickle cell disease from the harmless trait, in which a few cells can look the same.
- The data does not say which slides come from one person.
- File size and brightness alone tell ill from healthy with ROC AUC 0.79 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@sickle-cell
```
