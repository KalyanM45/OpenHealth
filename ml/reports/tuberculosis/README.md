# Tuberculosis: model report

Looks for signs of tuberculosis on a chest X-ray.

Version `256b3676b6`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Shenzhen chest X-ray set (Jaeger et al. 2014)](https://doi.org/10.3978/j.issn.2223-4292.2014.11.20) |
| Who | 662 people X-rayed at one hospital in Shenzhen, China, half of them with tuberculosis of the lungs |
| Size | 662 pictures of 662 people |
| To be flagged | 51% of pictures |
| Fingerprint | `da2bb8f624816819` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| No tuberculosis | no | 212 | 65 |
| Tuberculosis | yes | 219 | 67 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.0 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 431 pictures to learn from, 212 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 5% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.87 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Larger sets on the web mix ill people from one source with healthy people from another. | Used the smaller set from one hospital. | The model cannot tell people apart by the X-ray machine. |

## 4. Model

6 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0990 | 0.929 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1077 | 0.909 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1079 | 0.925 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1089 | 0.923 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1094 | 0.916 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1104 | 0.917 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.1019 | 0.924 |
| usual | 0.0721 | 0.967 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.088 | 0.950 | 0.821 | 0.939 | 0.932 | 0.873 | 0.879 | 0.387 | 1.161 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.068 | 0.964 | 0.895 | 0.954 | 0.952 | 0.923 | 0.924 | 0.432 | 0.956 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick usual.
- **Specificity** would pick usual.
- **ROC AUC** would pick usual.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick standard.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick usual.
- **NPV** would pick usual.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 224 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

132 pictures of 132 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.068 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.895 | 0.814 to 0.967 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.954 | 0.895 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.964 | 0.929 to 0.988 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.432 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.956 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.914 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.968 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.952 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.899 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.243 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.906 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.923 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.850 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.925 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.924 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 60 | 7 |
| Should not | 3 | 62 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 92% of pictures. ROC AUC averaged over kinds: 0.964.

| Kind | Test pictures | Flagged |
|---|---|---|
| No tuberculosis | 65 | 5% |
| Tuberculosis | 67 | 90% |

Rows are the truth, columns the model's first guess:

|  | No tuberculosis | Tuberculosis |
|---|---|---|
| **No tuberculosis** | 62 | 3 |
| **Tuberculosis** | 7 | 60 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.964 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.895 | passed |
| Specificity (healthy cleared) | at least 0.7 | 0.954 | passed |
| Brier skill (0 is guessing) | at least 0.3 | 0.729 | passed |

## 7. Limits

- It was tested on 132 people from the same hospital. X-rays from elsewhere may look different to it.
- Those without tuberculosis had clear lungs. Pneumonia, cancer and old scars may be mistaken for it.
- An X-ray cannot prove tuberculosis. A sample of spit can.
- File size and brightness alone tell ill from healthy with ROC AUC 0.87 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@tuberculosis
```
