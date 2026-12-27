# Thyroid nodule: model report

Judges a thyroid nodule on ultrasound.

Version `8bf5ac7656`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [TN5000 (Zhang et al. 2025)](https://doi.org/10.1038/s41597-025-05757-4) |
| Who | 5,000 ultrasound pictures of thyroid nodules from one hospital in Beijing, each checked with a biopsy |
| Size | 4,874 pictures of 4,874 pictures |
| To be flagged | 71% of pictures |
| Fingerprint | `ec7a56d08f9ac823` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Harmless nodule | no | 955 | 268 |
| Cancerous nodule | yes | 2345 | 724 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 2.5 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 3,300 pictures to learn from, 955 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 6% of the full range from picture to picture. |
| Hidden giveaways | no | File size and brightness alone tell ill from healthy with ROC AUC 0.54 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| No public set holds healthy thyroids next to nodules. | The model only judges a nodule that somebody has already found. | That limit is stated where the picture is asked for. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0728 | 0.953 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0763 | 0.950 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0773 | 0.950 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0800 | 0.945 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0829 | 0.938 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0835 | 0.938 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1010 | 0.919 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1100 | 0.899 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1199 | 0.877 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1211 | 0.875 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1897 | 0.666 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.2035 | 0.560 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **weights** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0663 | 0.958 |
| usual | 0.0678 | 0.958 |
| weights | 0.0632 | 0.960 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.082 | 0.942 | 0.921 | 0.817 | 0.932 | 0.926 | 0.893 | 0.623 | 0.805 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.071 | 0.949 | 0.941 | 0.832 | 0.938 | 0.939 | 0.911 | 0.641 | 0.933 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 224 px | 0.073 | 0.949 | 0.942 | 0.806 | 0.929 | 0.935 | 0.905 | 0.635 | 0.886 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick weights.
- **Specificity** would pick usual.
- **ROC AUC** would pick weights.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick usual or weights.
- **PR AUC** would pick standard.
- **Precision (PPV)** would pick usual.
- **NPV** would pick usual.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 224 pixels, approach `weights`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

992 pictures of 992 pictures held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.073 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.942 | 0.924 to 0.957 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.806 | 0.757 to 0.852 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.949 | 0.931 to 0.964 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.635 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.886 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.967 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.975 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.929 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.837 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.253 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.939 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.935 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.757 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.874 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.905 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 682 | 42 |
| Should not | 52 | 216 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 91% of pictures. ROC AUC averaged over kinds: 0.949.

| Kind | Test pictures | Flagged |
|---|---|---|
| Harmless nodule | 268 | 19% |
| Cancerous nodule | 724 | 94% |

Rows are the truth, columns the model's first guess:

|  | Harmless nodule | Cancerous nodule |
|---|---|---|
| **Harmless nodule** | 216 | 52 |
| **Cancerous nodule** | 42 | 682 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.8 | 0.949 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.942 | passed |
| Specificity (healthy cleared) | at least 0.45 | 0.806 | passed |
| Brier skill (0 is guessing) | at least 0.1 | 0.631 | passed |

## 7. Limits

- Every picture shows a nodule that a doctor wanted a biopsy of. Seven in ten were cancer, far more than among all nodules.
- It cannot tell whether there is a nodule at all.
- The data does not say which pictures come from one person.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@thyroid-nodule
```
