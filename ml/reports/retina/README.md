# Diabetic eye disease: model report

Grades the damage that diabetes does to the back of the eye.

Version `1754a9615d`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [APTOS 2019 Blindness Detection, resized to 224 pixels](https://www.kaggle.com/c/aptos2019-blindness-detection) |
| Who | retinal photographs of people with diabetes, taken by Aravind Eye Hospital in rural India |
| Size | 3,504 pictures of 3,504 photos |
| To be flagged | 49% of pictures |
| Fingerprint | `8a6c20b4b645efa0` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| No damage | no | 1168 | 359 |
| Mild damage | yes | 219 | 68 |
| Moderate damage | yes | 600 | 184 |
| Severe damage | yes | 115 | 35 |
| New blood vessels | yes | 176 | 54 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 10.2 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224 pixels. |
| Varying the pictures | yes | 2,278 pictures to learn from, 115 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 6% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.89 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| The original photos differ in size, and the size alone says a lot about the grade. | Used the copy in which every photo was brought to 224 pixels. | Size can no longer give the answer away. The report shows what file facts still reveal. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0187 | 0.997 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0214 | 0.993 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0225 | 0.995 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0238 | 0.992 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0253 | 0.993 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0258 | 0.989 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0266 | 0.992 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0270 | 0.992 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0291 | 0.990 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0327 | 0.989 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0340 | 0.990 |
| weights | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0504 | 0.981 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0229 | 0.994 |
| usual | 0.0168 | 0.995 |
| weights | 0.0189 | 0.996 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.014 | 0.998 | 0.977 | 0.989 | 0.988 | 0.982 | 0.983 | 0.470 | 1.275 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.010 | 0.999 | 0.985 | 0.989 | 0.988 | 0.987 | 0.987 | 0.474 | 1.138 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 224 px | 0.010 | 0.999 | 0.988 | 0.989 | 0.988 | 0.988 | 0.989 | 0.476 | 1.205 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick weights.
- **ROC AUC** would pick usual.
- **Net benefit** would pick weights.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick weights.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick weights.
- **NPV** would pick weights.
- **Log loss** would pick usual.
- **F2** would pick weights.
- **F1** would pick weights.
- **MCC** would pick weights.
- **Balanced accuracy** would pick weights.
- **Accuracy** would pick weights.

In use: convnext_tiny, 224 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

700 pictures of 700 photos held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.010 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.985 | 0.973 to 0.997 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.989 | 0.977 to 0.997 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.999 | 0.998 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.474 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.138 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.996 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.999 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.988 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.986 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.038 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.986 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.987 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.974 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.987 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.987 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 336 | 5 |
| Should not | 4 | 355 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 84% of pictures. ROC AUC averaged over kinds: 0.958.

| Kind | Test pictures | Flagged |
|---|---|---|
| No damage | 359 | 1% |
| Mild damage | 68 | 96% |
| Moderate damage | 184 | 99% |
| Severe damage | 35 | 100% |
| New blood vessels | 54 | 98% |

Rows are the truth, columns the model's first guess:

|  | No damage | Mild damage | Moderate damage | Severe damage | New blood vessels |
|---|---|---|---|---|---|
| **No damage** | 355 | 1 | 3 | 0 | 0 |
| **Mild damage** | 6 | 35 | 27 | 0 | 0 |
| **Moderate damage** | 1 | 19 | 156 | 2 | 6 |
| **Severe damage** | 0 | 0 | 21 | 9 | 5 |
| **New blood vessels** | 1 | 4 | 11 | 4 | 34 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.999 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.985 | passed |
| Specificity (healthy cleared) | at least 0.75 | 0.989 | passed |
| Brier skill (0 is guessing) | at least 0.4 | 0.960 | passed |

## 7. Limits

- The data does not say which photos belong to one person, so both eyes of someone can sit in training and test.
- It looks for damage by diabetes only. Glaucoma, cataract and other eye diseases are not covered.
- Doctors often disagree by one grade, and so does the model.
- File size and brightness alone tell ill from healthy with ROC AUC 0.89 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@retina
```
