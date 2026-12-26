# Nail disease: model report

Compares a nail with healthy ones and with five diseases.

Version `cb857da9d7`, resnet18, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Nail Disease Detection Dataset](https://www.kaggle.com/datasets/nikhilgurav21/nail-disease-detection-dataset) |
| Who | photos of nails collected from the web |
| Size | 3,835 pictures of 1,337 photos |
| To be flagged | 91% of pictures |
| Fingerprint | `46456cc4341a0072` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy nail | no | 224 | 68 |
| Pitting | yes | 425 | 131 |
| Ram's horn nail | yes | 449 | 138 |
| Clubbing | yes | 510 | 156 |
| Blue finger | yes | 396 | 123 |
| Melanoma under the nail | yes | 489 | 150 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 2.3 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 2,493 pictures to learn from, 224 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 16% of the full range from picture to picture. |
| Hidden giveaways | no | File size and brightness alone tell ill from healthy with ROC AUC 0.64 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| Every photo appears several times, turned or recoloured, and the copies share a name. | Treated all copies of a photo as one. | No copy of a training photo sits in the test. |

## 4. Model

12 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0026 | 1.000 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0030 | 1.000 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0032 | 1.000 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0034 | 0.995 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0034 | 0.998 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.0034 | 0.998 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0034 | 0.998 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0035 | 0.996 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0035 | 0.993 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0035 | 0.993 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0068 | 0.994 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0108 | 0.993 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **standard** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0032 | 0.998 |
| usual | 0.0032 | 1.000 |
| weights | 0.0032 | 1.000 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.004 | 0.999 | 0.999 | 0.956 | 0.996 | 0.997 | 0.995 | 0.906 | 1.046 |
| usual (learn from the pictures as they are) | convnext_tiny, 224 px | 0.003 | 1.000 | 1.000 | 0.956 | 0.996 | 0.998 | 0.996 | 0.907 | 5.122 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 224 px | 0.002 | 1.000 | 1.000 | 0.971 | 0.997 | 0.999 | 0.997 | 0.909 | 8.275 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick weights.
- **Sensitivity (recall)** would pick usual or weights.
- **Specificity** would pick weights.
- **ROC AUC** would pick usual or weights.
- **Net benefit** would pick weights.
- **Calibration slope** would pick standard.
- **Expected / observed** would pick usual or weights.
- **PR AUC** would pick usual or weights.
- **Precision (PPV)** would pick weights.
- **NPV** would pick usual or weights.
- **Log loss** would pick weights.
- **F2** would pick weights.
- **F1** would pick weights.
- **MCC** would pick weights.
- **Balanced accuracy** would pick weights.
- **Accuracy** would pick weights.

In use: resnet18, 224 pixels, approach `standard`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

766 pictures of 267 photos held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.004 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.999 | 0.996 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.956 | 0.903 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.999 | 0.998 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.906 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.046 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.999 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 1.000 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.996 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.985 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.015 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.998 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.997 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.967 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.977 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.995 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 697 | 1 |
| Should not | 3 | 65 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 95% of pictures. ROC AUC averaged over kinds: 0.997.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy nail | 68 | 4% |
| Pitting | 131 | 100% |
| Ram's horn nail | 138 | 100% |
| Clubbing | 156 | 99% |
| Blue finger | 123 | 100% |
| Melanoma under the nail | 150 | 100% |

Rows are the truth, columns the model's first guess:

|  | Healthy nail | Pitting | Ram's horn nail | Clubbing | Blue finger | Melanoma under the nail |
|---|---|---|---|---|---|---|
| **Healthy nail** | 65 | 0 | 0 | 0 | 1 | 2 |
| **Pitting** | 0 | 130 | 1 | 0 | 0 | 0 |
| **Ram's horn nail** | 0 | 2 | 133 | 0 | 0 | 3 |
| **Clubbing** | 1 | 1 | 0 | 142 | 7 | 5 |
| **Blue finger** | 0 | 0 | 0 | 6 | 115 | 2 |
| **Melanoma under the nail** | 0 | 2 | 0 | 2 | 2 | 144 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.999 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.999 | passed |
| Specificity (healthy cleared) | at least 0.7 | 0.956 | passed |
| Brier skill (0 is guessing) | at least 0.2 | 0.954 | passed |

## 7. Limits

- The photos come from the web, and nobody confirmed the diagnoses.
- It knows five diseases. Fungus, the most common one, is not among them.
- Healthy nails are the smallest group in the data, so healthy nails are flagged too often.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@nails
```
