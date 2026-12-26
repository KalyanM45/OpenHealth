# Knee arthritis: model report

Grades arthritis on a knee X-ray, from none to severe.

Version `d8943197c4`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Knee osteoarthritis severity grading (Chen 2018), from the Osteoarthritis Initiative](https://data.mendeley.com/datasets/56rmx5bjcr/1) |
| Who | knee X-rays from a US study of people aged 45 to 79 who had arthritis or a raised risk of it |
| Size | 8,260 pictures of 4,130 people |
| To be flagged | 43% of pictures |
| Fingerprint | `9224efa3346c05b8` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| No arthritis | no | 2111 | 650 |
| Doubtful signs | no | 980 | 284 |
| Mild arthritis | yes | 1403 | 454 |
| Moderate arthritis | yes | 710 | 216 |
| Severe arthritis | yes | 164 | 50 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 12.9 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224 pixels. |
| Varying the pictures | yes | 5,368 pictures to learn from, 164 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 11% of the full range from picture to picture. |
| Hidden giveaways | no | File size and brightness alone tell ill from healthy with ROC AUC 0.54 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Doctors themselves disagree about "doubtful" knees. | Flagged from grade 2, the usual line for arthritis on an X-ray. | Most mistakes sit around that line. See the table of kinds. |
| Both knees of a person are in the data. | Kept both on the same side of the split. | The test people are new to the model. |

## 4. Model

32 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1013 | 0.929 |
| focus | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1026 | 0.926 |
| focus | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1035 | 0.925 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1036 | 0.927 |
| focus | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1037 | 0.925 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1056 | 0.924 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1066 | 0.920 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1080 | 0.920 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1087 | 0.919 |
| copies | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1089 | 0.921 |
| copies | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1110 | 0.916 |
| copies | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1126 | 0.916 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1268 | 0.888 |
| copies | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1292 | 0.884 |
| focus | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1293 | 0.884 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1300 | 0.883 |
| focus | convnext_tiny | 224 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.1306 | 0.881 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1308 | 0.884 |
| copies | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1309 | 0.881 |
| copies | convnext_tiny | 224 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.1314 | 0.882 |
| copies | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.05 | 0.1315 | 0.878 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.05 | 0.1340 | 0.877 |
| focus | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1344 | 0.874 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1346 | 0.873 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1349 | 0.870 |
| usual | convnext_tiny | 224 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.1372 | 0.872 |
| focus | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1393 | 0.861 |
| copies | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1396 | 0.865 |
| weights | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1407 | 0.867 |
| weights | convnext_tiny | 224 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.1594 | 0.830 |
| weights | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.05 | 0.2239 | 0.675 |
| focus | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.05 | 0.2425 | 0.576 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0974 | 0.934 |
| usual | 0.0856 | 0.949 |
| weights | 0.0895 | 0.945 |
| copies | 0.0901 | 0.944 |
| focus | 0.0857 | 0.950 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.085 | 0.952 | 0.907 | 0.828 | 0.802 | 0.851 | 0.862 | 0.357 | 1.094 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.077 | 0.960 | 0.935 | 0.837 | 0.816 | 0.871 | 0.880 | 0.375 | 1.020 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 224 px | 0.081 | 0.958 | 0.921 | 0.834 | 0.810 | 0.862 | 0.872 | 0.367 | 1.070 |
| copies (rare kinds are shown more often) | convnext_tiny, 224 px | 0.083 | 0.955 | 0.911 | 0.835 | 0.810 | 0.858 | 0.868 | 0.361 | 1.051 |
| focus (pictures it already gets right count less (focal loss)) | convnext_tiny, 224 px | 0.082 | 0.956 | 0.924 | 0.837 | 0.814 | 0.865 | 0.875 | 0.369 | 0.914 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick usual.
- **Specificity** would pick usual or focus.
- **ROC AUC** would pick usual.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick usual or weights.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick usual.
- **NPV** would pick usual.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 224 pixels, approach `usual`. Pictures with a probability of 26% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

1,654 pictures of 827 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.077 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.935 | 0.915 to 0.952 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.837 | 0.810 to 0.863 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.960 | 0.950 to 0.968 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.375 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.020 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.990 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.954 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.816 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.943 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.253 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.908 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.871 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.765 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.886 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.880 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 673 | 47 |
| Should not | 152 | 782 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 73% of pictures. ROC AUC averaged over kinds: 0.923.

| Kind | Test pictures | Flagged |
|---|---|---|
| No arthritis | 650 | 7% |
| Doubtful signs | 284 | 37% |
| Mild arthritis | 454 | 90% |
| Moderate arthritis | 216 | 100% |
| Severe arthritis | 50 | 100% |

Rows are the truth, columns the model's first guess:

|  | No arthritis | Doubtful signs | Mild arthritis | Moderate arthritis | Severe arthritis |
|---|---|---|---|---|---|
| **No arthritis** | 577 | 48 | 25 | 0 | 0 |
| **Doubtful signs** | 149 | 69 | 64 | 2 | 0 |
| **Mild arthritis** | 41 | 45 | 341 | 26 | 1 |
| **Moderate arthritis** | 0 | 4 | 30 | 179 | 3 |
| **Severe arthritis** | 0 | 0 | 0 | 5 | 45 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.85 | 0.960 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.935 | passed |
| Specificity (healthy cleared) | at least 0.6 | 0.837 | passed |
| Brier skill (0 is guessing) | at least 0.2 | 0.685 | passed |

## 7. Limits

- Doctors often disagree on the lower grades, above all on 'doubtful'. So does the model.
- It needs a cut-out of one knee from a standing X-ray. A picture of both knees will not work.
- An X-ray does not show how much a knee hurts.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@knee-arthritis
```
