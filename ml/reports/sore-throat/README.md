# Sore throat: model report

Looks for swelling, redness and coating at the back of the throat.

Version `36dcc06dae`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Pharyngitis images (Yoo et al. 2020)](https://doi.org/10.1016/j.compbiomed.2020.103980) |
| Who | about 350 photos of throats, collected from the web and checked by doctors |
| Size | 362 pictures of 355 photos |
| To be flagged | 41% of pictures |
| Fingerprint | `d11036e2dc7c08b9` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy throat | no | 141 | 42 |
| Inflamed throat | yes | 96 | 30 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.5 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 237 pictures to learn from, 96 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 10% of the full range from picture to picture. |
| Hidden giveaways | no | File size and brightness alone tell ill from healthy with ROC AUC 0.61 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Photos from the web appear in slightly different versions. | Nearly identical photos are kept on one side. | A small but honest test. |

## 4. Model

6 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0000 | 1.000 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0000 | 1.000 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0030 | 1.000 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0443 | 0.990 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0552 | 0.982 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0735 | 0.966 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0506 | 0.981 |
| usual | 0.0192 | 0.997 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.090 | 0.970 | 0.800 | 0.929 | 0.889 | 0.842 | 0.875 | 0.292 | 0.662 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.048 | 0.991 | 1.000 | 0.929 | 0.909 | 0.952 | 0.958 | 0.375 | 0.552 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick usual.
- **Specificity** would pick standard or usual.
- **ROC AUC** would pick usual.
- **Net benefit** would pick usual.
- **Calibration slope** would pick standard.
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

72 pictures of 71 photos held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.048 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 1.000 | 1.000 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.929 | 0.841 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.991 | 0.969 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.375 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.552 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.096 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.987 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.909 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 1.000 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.241 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.980 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.952 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.919 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.964 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.958 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 30 | 0 |
| Should not | 3 | 39 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 96% of pictures. ROC AUC averaged over kinds: 0.991.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy throat | 42 | 7% |
| Inflamed throat | 30 | 100% |

Rows are the truth, columns the model's first guess:

|  | Healthy throat | Inflamed throat |
|---|---|---|
| **Healthy throat** | 39 | 3 |
| **Inflamed throat** | 0 | 30 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.8 | 0.991 | passed |
| Sensitivity (cases caught) | at least 0.8 | 1.000 | passed |
| Specificity (healthy cleared) | at least 0.55 | 0.929 | passed |
| Brier skill (0 is guessing) | at least 0.1 | 0.803 | passed |

## 7. Limits

- About 350 photos are very few. Its result on the test photos is a rough estimate.
- It cannot tell a virus from bacteria. Only a swab can.
- The photos come from the web and show clear cases. Mild redness is harder.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@sore-throat
```
