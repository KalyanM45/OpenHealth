# Mpox: model report

Compares a rash with photos of mpox, chickenpox and measles.

Version `6e85b516aa`, resnet18, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Monkeypox Skin Lesion Dataset (Ali et al. 2022)](https://arxiv.org/abs/2207.03342) |
| Who | 227 photos of rashes of 161 people, collected from news sites and medical web pages |
| Size | 227 pictures of 161 people |
| To be flagged | 45% of pictures |
| Fingerprint | `e061dd0815a5bf4e` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Chickenpox or measles | no | 80 | 26 |
| Mpox | yes | 61 | 23 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.3 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224 pixels. |
| Varying the pictures | yes | 141 pictures to learn from, 61 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 14% of the full range from picture to picture. |
| Hidden giveaways | no | File size and brightness alone tell ill from healthy with ROC AUC 0.64 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| The data comes with ready-made training folders full of turned and stretched copies. | Used the 228 original photos only, and kept each person on one side. | A small but honest test. |

## 4. Model

6 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1731 | 0.807 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1736 | 0.807 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1953 | 0.754 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1985 | 0.743 |
| usual | resnet18 | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.2008 | 0.705 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.2042 | 0.722 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **standard** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.2030 | 0.722 |
| usual | 0.2030 | 0.722 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.152 | 0.923 | 1.000 | 0.231 | 0.535 | 0.697 | 0.592 | 0.326 | 3.514 |
| usual (learn from the pictures as they are) | resnet18, 224 px | 0.152 | 0.923 | 1.000 | 0.231 | 0.535 | 0.697 | 0.592 | 0.326 | 3.514 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick standard or usual.
- **Sensitivity (recall)** would pick standard or usual.
- **Specificity** would pick standard or usual.
- **ROC AUC** would pick standard or usual.
- **Net benefit** would pick standard or usual.
- **Calibration slope** would pick standard or usual.
- **Expected / observed** would pick standard or usual.
- **PR AUC** would pick standard or usual.
- **Precision (PPV)** would pick standard or usual.
- **NPV** would pick standard or usual.
- **Log loss** would pick standard or usual.
- **F2** would pick standard or usual.
- **F1** would pick standard or usual.
- **MCC** would pick standard or usual.
- **Balanced accuracy** would pick standard or usual.
- **Accuracy** would pick standard or usual.

In use: resnet18, 224 pixels, approach `standard`. Pictures with a probability of 26% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

49 pictures of 32 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.152 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 1.000 | 1.000 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.231 | 0.071 to 0.462 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.923 | 0.819 to 0.991 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.326 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 3.514 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.081 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.927 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.535 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 1.000 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.481 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.852 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.697 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.351 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.615 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.592 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 23 | 0 |
| Should not | 20 | 6 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 86% of pictures. ROC AUC averaged over kinds: 0.923.

| Kind | Test pictures | Flagged |
|---|---|---|
| Chickenpox or measles | 26 | 77% |
| Mpox | 23 | 100% |

Rows are the truth, columns the model's first guess:

|  | Chickenpox or measles | Mpox |
|---|---|---|
| **Chickenpox or measles** | 22 | 4 |
| **Mpox** | 3 | 20 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.8 | 0.923 | passed |
| Sensitivity (cases caught) | at least 0.8 | 1.000 | passed |
| Specificity (healthy cleared) | at least 0.5 | 0.231 | **failed** |
| Brier skill (0 is guessing) | at least 0.1 | 0.389 | passed |

## 7. Limits

- 227 photos are very few. Its result on the test photos is a rough estimate.
- It has only seen mpox, chickenpox and measles. Every other rash, and healthy skin, will be put into one of the two groups.
- The photos come from the web, and nobody checked the diagnoses with a laboratory test.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@mpox
```
