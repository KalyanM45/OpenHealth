# Leukaemia: model report

Looks at one white blood cell for signs of acute lymphoblastic leukaemia.

Version `7294270a41`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [C-NMC 2019 (Gupta et al.)](https://doi.org/10.7937/tcia.2019.dc64i46r) |
| Who | 10,661 white blood cells of 73 people from one hospital in New Delhi, India |
| Size | 10,522 pictures of 72 people |
| To be flagged | 68% of pictures |
| Fingerprint | `19e237f8064d502c` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy white blood cell | no | 2160 | 639 |
| Leukaemia cell | yes | 5133 | 1148 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 2.4 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 7,293 pictures to learn from, 2,160 of the rarest kind. |
| Uneven light | no | Average brightness differs by 1% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.78 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Thousands of cells come from only 73 people. | Kept all cells of a person on one side. | Lower scores than those often quoted, but for people it has never seen. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 320 | variation strong, learning rate 0.0003, weight decay 0.01 | 0.1244 | 0.866 |
| weights | convnext_tiny | 320 | variation strong, learning rate 0.0003, weight decay 0.01 | 0.1255 | 0.869 |
| usual | convnext_tiny | 320 | variation strong, learning rate 0.0003, weight decay 0.05 | 0.1286 | 0.846 |
| weights | convnext_tiny | 320 | variation strong, learning rate 0.0003, weight decay 0.05 | 0.1299 | 0.847 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1416 | 0.804 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1419 | 0.806 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1559 | 0.771 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.001, weight decay 0.01 | 0.1573 | 0.840 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1610 | 0.775 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1623 | 0.776 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1642 | 0.725 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.001, weight decay 0.01 | 0.2347 | 0.804 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.1131 | 0.885 |
| usual | 0.1029 | 0.924 |
| weights | 0.1113 | 0.912 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.065 | 0.964 | 0.970 | 0.831 | 0.911 | 0.940 | 0.920 | 0.562 | 1.589 |
| usual (learn from the pictures as they are) | convnext_tiny, 320 px | 0.056 | 0.970 | 0.995 | 0.809 | 0.903 | 0.947 | 0.928 | 0.571 | 1.712 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 320 px | 0.055 | 0.973 | 0.994 | 0.828 | 0.912 | 0.951 | 0.934 | 0.577 | 1.734 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick weights.
- **Sensitivity (recall)** would pick usual.
- **Specificity** would pick standard.
- **ROC AUC** would pick weights.
- **Net benefit** would pick weights.
- **Calibration slope** would pick standard.
- **Expected / observed** would pick standard.
- **PR AUC** would pick weights.
- **Precision (PPV)** would pick weights.
- **NPV** would pick usual.
- **Log loss** would pick usual.
- **F2** would pick weights.
- **F1** would pick weights.
- **MCC** would pick weights.
- **Balanced accuracy** would pick weights.
- **Accuracy** would pick weights.

In use: convnext_tiny, 320 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

1,787 pictures of 14 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.056 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.995 | 0.986 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.809 | 0.093 to 0.922 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.970 | 0.797 to 0.994 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.571 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.712 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.036 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.980 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.903 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.989 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.208 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.975 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.947 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.847 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.902 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.928 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 1142 | 6 |
| Should not | 122 | 517 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 93% of pictures. ROC AUC averaged over kinds: 0.970.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy white blood cell | 639 | 19% |
| Leukaemia cell | 1148 | 99% |

Rows are the truth, columns the model's first guess:

|  | Healthy white blood cell | Leukaemia cell |
|---|---|---|
| **Healthy white blood cell** | 517 | 122 |
| **Leukaemia cell** | 6 | 1142 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.85 | 0.970 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.995 | passed |
| Specificity (healthy cleared) | at least 0.6 | 0.809 | passed |
| Brier skill (0 is guessing) | at least 0.2 | 0.755 | passed |

## 7. Limits

- It reads one cut-out cell at a time. A diagnosis needs many cells, a doctor and further tests.
- All cells were stained and photographed in one laboratory. Other laboratories' pictures may look different to it.
- It knows acute lymphoblastic leukaemia only, the most common cancer in children.
- File size and brightness alone tell ill from healthy with ROC AUC 0.78 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@leukaemia
```
