# Malaria: model report

Looks for a malaria parasite inside one red blood cell.

Version `c62581cabf`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [NIH malaria cell images (Rajaraman et al. 2018)](https://lhncbc.nlm.nih.gov/LHC-research/LHC-projects/image-processing/malaria-datasheet.html) |
| Who | 27,558 stained red blood cells from about 200 people at one hospital in Chittagong, Bangladesh |
| Size | 27,558 pictures of 200 people |
| To be flagged | 50% of pictures |
| Fingerprint | `0a949556b2414159` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Healthy red blood cell | no | 8911 | 2810 |
| Cell with a malaria parasite | yes | 8439 | 1940 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | no | The largest kind has 1.1 times as many pictures as the smallest. |
| Picture size | no | The originals are large enough for 128 pixels. |
| Varying the pictures | no | 17,350 pictures to learn from, 8,439 of the rarest kind. |
| Uneven light | no | Average brightness differs by 5% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.72 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| 27,558 cells come from only 200 people. | Kept all cells of a person on one side. | Results are lower than those of studies that split by cell, and closer to what a new patient would get. |
| The first version caught only 85% in the test. Its cut-off was 99%, so it cleared cells it called 95% likely to be infected. | No cut-off may be above 50% any more, for any model. The model was trained and tested again. | The flaw was noticed through the test, so the new catch rate is a little less independent than the others. |

## 4. Model

8 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0296 | 0.990 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0296 | 0.990 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.0001, weight decay 0.01 | 0.0301 | 0.992 |
| usual | resnet18 | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0313 | 0.989 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01, smoothing 0.1 | 0.0318 | 0.982 |
| usual | efficientnet_b0 | 128 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0322 | 0.988 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.01 | 0.0351 | 0.981 |
| usual | convnext_tiny | 128 | variation light, learning rate 0.001, weight decay 0.05 | 0.0375 | 0.975 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0230 | 0.995 |
| usual | 0.0219 | 0.996 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 128 px | 0.030 | 0.994 | 0.975 | 0.956 | 0.939 | 0.956 | 0.964 | 0.372 | 1.107 |
| usual (learn from the pictures as they are) | convnext_tiny, 128 px | 0.025 | 0.995 | 0.973 | 0.963 | 0.948 | 0.961 | 0.967 | 0.376 | 1.036 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick standard.
- **Specificity** would pick usual.
- **ROC AUC** would pick usual.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick usual.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick usual.
- **NPV** would pick standard.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

In use: convnext_tiny, 128 pixels, approach `usual`. Pictures with a probability of 50% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

4,750 pictures of 40 people held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.025 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.973 | 0.955 to 0.983 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.963 | 0.951 to 0.975 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.995 | 0.992 to 0.997 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.376 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.036 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.070 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.992 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.948 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.981 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.100 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.968 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.961 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.933 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.968 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.967 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 1888 | 52 |
| Should not | 103 | 2707 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 97% of pictures. ROC AUC averaged over kinds: 0.995.

| Kind | Test pictures | Flagged |
|---|---|---|
| Healthy red blood cell | 2810 | 4% |
| Cell with a malaria parasite | 1940 | 97% |

Rows are the truth, columns the model's first guess:

|  | Healthy red blood cell | Cell with a malaria parasite |
|---|---|---|
| **Healthy red blood cell** | 2707 | 103 |
| **Cell with a malaria parasite** | 52 | 1888 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.95 | 0.995 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.973 | passed |
| Specificity (healthy cleared) | at least 0.9 | 0.963 | passed |
| Brier skill (0 is guessing) | at least 0.5 | 0.896 | passed |

## 7. Limits

- It reads one cut-out cell at a time. A diagnosis needs hundreds of cells from the same blood smear.
- All parasites are of one species, Plasmodium falciparum. Others may be missed.
- All slides were stained and photographed the same way. Other laboratories' slides may look different to it.
- File size and brightness alone tell ill from healthy with ROC AUC 0.72 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@malaria
```
