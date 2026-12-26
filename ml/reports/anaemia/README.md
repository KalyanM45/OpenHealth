# Anaemia: model report

Judges the colour of the inner lower eyelid.

Version `7580b49065`, efficientnet b0, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Eyes-Defy-Anemia (Dimauro et al. 2022)](https://doi.org/10.21227/t5s2-4j73) |
| Who | about 215 people in Italy and India, photographed with a phone next to a blood test |
| Size | 184 pictures of 184 people |
| To be flagged | 38% of pictures |
| Fingerprint | `4636959aa2ae17c5` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Enough haemoglobin | no | 75 | 23 |
| Low haemoglobin | yes | 45 | 14 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.7 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 120 pictures to learn from, 45 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 6% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.77 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| The photos show the whole eye with skin and lashes. | Cut out the inner eyelid along the outline that the makers drew. | The colour that matters fills the picture. The app asks for the same crop. |

## 4. Model

6 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | efficientnet_b0 | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0938 | 0.935 |
| usual | efficientnet_b0 | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0957 | 0.935 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1026 | 0.929 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1122 | 0.923 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1125 | 0.906 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1499 | 0.865 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.1334 | 0.906 |
| usual | 0.1022 | 0.941 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.228 | 0.770 | 0.714 | 0.739 | 0.625 | 0.667 | 0.730 | 0.169 | 0.396 |
| usual (learn from the pictures as they are) | efficientnet_b0, 320 px | 0.221 | 0.779 | 0.500 | 0.783 | 0.583 | 0.538 | 0.676 | 0.054 | 0.483 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick standard.
- **Specificity** would pick usual.
- **ROC AUC** would pick usual.
- **Net benefit** would pick standard.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick standard.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick standard.
- **NPV** would pick standard.
- **Log loss** would pick usual.
- **F2** would pick standard.
- **F1** would pick standard.
- **MCC** would pick standard.
- **Balanced accuracy** would pick standard.
- **Accuracy** would pick standard.

In use: efficientnet_b0, 320 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

37 pictures of 37 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.221 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.500 | 0.235 to 0.750 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.783 | 0.593 to 0.926 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.779 | 0.609 to 0.907 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.054 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.483 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.907 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.594 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.583 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.720 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.640 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.515 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.538 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.293 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.641 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.676 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 7 | 7 |
| Should not | 5 | 18 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 68% of pictures. ROC AUC averaged over kinds: 0.779.

| Kind | Test pictures | Flagged |
|---|---|---|
| Enough haemoglobin | 23 | 22% |
| Low haemoglobin | 14 | 50% |

Rows are the truth, columns the model's first guess:

|  | Enough haemoglobin | Low haemoglobin |
|---|---|---|
| **Enough haemoglobin** | 18 | 5 |
| **Low haemoglobin** | 7 | 7 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.8 | 0.779 | **failed** |
| Sensitivity (cases caught) | at least 0.8 | 0.500 | **failed** |
| Specificity (healthy cleared) | at least 0.5 | 0.783 | passed |
| Brier skill (0 is guessing) | at least 0.1 | 0.060 | **failed** |

## 7. Limits

- About 215 people are very few. Its result on the test photos is a rough estimate.
- The light and the camera change how red an eyelid looks.
- Anaemia here means less than 13 g/dl of haemoglobin for men and less than 12 for women, as the WHO defines it.
- File size and brightness alone tell ill from healthy with ROC AUC 0.77 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@anaemia
```
