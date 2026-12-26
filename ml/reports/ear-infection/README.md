# Ear infection: model report

Looks at the eardrum for an infection of the middle or outer ear.

Version `cdf8972ef6`, convnext tiny, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Eardrum Dataset (Basaran et al. 2020)](https://doi.org/10.1016/j.bspc.2019.101734) |
| Who | 925 otoscope photos of patients at one hospital in Ankara, Turkey |
| Size | 834 pictures of 813 photos |
| To be flagged | 25% of pictures |
| Fingerprint | `fdd7013761e77e98` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy eardrum | no | 300 | 93 |
| Earwax | no | 90 | 27 |
| Old scars on the eardrum | no | 18 | 5 |
| Middle ear infection | yes | 71 | 23 |
| Long-lasting middle ear infection | yes | 36 | 12 |
| Outer ear infection | yes | 24 | 8 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 16.7 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 539 pictures to learn from, 18 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 11% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.68 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Three kinds have fewer than 20 photos each. | Left them out. | Six kinds that can be learned and tested. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0754 | 0.951 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0829 | 0.953 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0836 | 0.942 |
| usual | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0850 | 0.950 |
| usual | resnet18 | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0926 | 0.935 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1017 | 0.918 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1047 | 0.907 |
| usual | resnet18 | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1062 | 0.907 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1075 | 0.919 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1138 | 0.886 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1226 | 0.878 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1469 | 0.803 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **weights** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0803 | 0.935 |
| usual | 0.0803 | 0.935 |
| weights | 0.0657 | 0.950 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.097 | 0.881 | 0.791 | 0.832 | 0.618 | 0.694 | 0.821 | 0.172 | 0.850 |
| usual (learn from the pictures as they are) | resnet18, 224 px | 0.097 | 0.881 | 0.791 | 0.832 | 0.618 | 0.694 | 0.821 | 0.172 | 0.850 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 224 px | 0.091 | 0.904 | 0.837 | 0.816 | 0.610 | 0.706 | 0.821 | 0.190 | 1.147 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick weights.
- **Sensitivity (recall)** would pick weights.
- **Specificity** would pick standard or usual.
- **ROC AUC** would pick weights.
- **Net benefit** would pick weights.
- **Calibration slope** would pick weights.
- **Expected / observed** would pick standard or usual.
- **PR AUC** would pick weights.
- **Precision (PPV)** would pick standard or usual.
- **NPV** would pick weights.
- **Log loss** would pick weights.
- **F2** would pick weights.
- **F1** would pick weights.
- **MCC** would pick weights.
- **Balanced accuracy** would pick weights.

In use: convnext_tiny, 224 pixels, approach `weights`. Pictures with a probability of 15% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

168 pictures of 162 photos held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.091 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.837 | 0.702 to 0.952 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.816 | 0.748 to 0.880 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.904 | 0.815 to 0.969 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.190 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.147 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.884 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.851 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.610 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.936 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.305 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.779 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.706 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.597 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.827 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.821 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 36 | 7 |
| Should not | 23 | 102 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 80% of pictures. ROC AUC averaged over kinds: 0.928.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy eardrum | 93 | 19% |
| Earwax | 27 | 15% |
| Old scars on the eardrum | 5 | 20% |
| Middle ear infection | 23 | 91% |
| Long-lasting middle ear infection | 12 | 83% |
| Outer ear infection | 8 | 62% |

Rows are the truth, columns the model's first guess:

|  | Healthy eardrum | Earwax | Old scars on the eardrum | Middle ear infection | Long-lasting middle ear infection | Outer ear infection |
|---|---|---|---|---|---|---|
| **Healthy eardrum** | 89 | 3 | 0 | 1 | 0 | 0 |
| **Earwax** | 4 | 22 | 0 | 0 | 0 | 1 |
| **Old scars on the eardrum** | 4 | 0 | 1 | 0 | 0 | 0 |
| **Middle ear infection** | 11 | 0 | 0 | 12 | 0 | 0 |
| **Long-lasting middle ear infection** | 0 | 0 | 2 | 1 | 7 | 2 |
| **Outer ear infection** | 2 | 2 | 0 | 0 | 1 | 3 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.904 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.837 | **failed** |
| Specificity (healthy cleared) | at least 0.75 | 0.816 | passed |
| Brier skill (0 is guessing) | at least 0.3 | 0.524 | passed |

## 7. Limits

- The data does not say which photos come from one person. Both ears of someone can sit in training and test.
- Outer ear infections and scars are rare in the data, so the exact kind is less certain than the main result.
- It needs a photo taken with an otoscope. A phone at the ear does not reach the eardrum.
- File size and brightness alone tell ill from healthy with ROC AUC 0.68 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@ear-infection
```
