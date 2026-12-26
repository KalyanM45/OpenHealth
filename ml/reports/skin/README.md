# Skin cancer: model report

Compares a skin spot with seven common kinds, three of which are cancer or can turn into it.

Version `b9d4353be3`, convnext tiny, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [HAM10000 (Tschandl et al. 2018)](https://doi.org/10.7910/DVN/DBW86T) |
| Who | 10,015 dermatoscope photos of 7,470 skin spots, from clinics in Austria and Australia |
| Size | 10,013 pictures of 7,470 skin spots |
| To be flagged | 20% of pictures |
| Fingerprint | `9c3fffba9a852247` |

| Kind | Flagged | Pictures to learn from | Pictures in the test |
|---|---|---|---|
| Mole | no | 4379 | 1344 |
| Harmless age spot or keratosis | no | 723 | 217 |
| Dermatofibroma | no | 73 | 25 |
| Blood vessel mark | no | 87 | 27 |
| Actinic keratosis or Bowen's disease | yes | 211 | 70 |
| Basal cell carcinoma | yes | 341 | 97 |
| Melanoma | yes | 733 | 223 |

## 2. What the data shows

The trainer looked at the pictures and chose by itself which topics apply:

| Topic | Applies | Why |
|---|---|---|
| Which network | yes | There is no single best one, so 3 are compared for every approach. |
| Uneven kinds | yes | The largest kind has 60.0 times as many pictures as the smallest. |
| Picture size | yes | The originals are large enough for 128, 224, 320 pixels. |
| Varying the pictures | yes | 6,547 pictures to learn from, 73 of the rarest kind. |
| Uneven light | yes | Average brightness differs by 8% of the full range from picture to picture. |
| Hidden giveaways | yes | File size and brightness alone tell ill from healthy with ROC AUC 0.70 (0.50 is guessing). |

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| There are 60 times as many moles as dermatofibromas, and many spots were photographed more than once. | Kept photos of a spot together, and let four ways of dealing with rare kinds compete. | See the comparison under Model. |
| Missing a cancer is worse than checking a mole for nothing. | Three kinds are flagged as a group, with a cut-off that aims to catch 90% of them. | The exact kind is shown too, but does not decide whether a spot is flagged. |

## 4. Model

16 short runs, each on part of the pictures. They only choose what gets trained in full:

| Approach | Network | Pixels | Settings | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|---|---|---|
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.0879 | 0.913 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0895 | 0.917 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0904 | 0.906 |
| usual | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.0922 | 0.909 |
| usual | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0971 | 0.898 |
| weights | resnet18 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0978 | 0.903 |
| usual | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.0981 | 0.888 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, smoothing 0.1, light evened out | 0.1004 | 0.886 |
| weights | convnext_tiny | 320 | variation light, learning rate 0.0003, weight decay 0.05, light evened out | 0.1014 | 0.883 |
| weights | efficientnet_b0 | 224 | variation light, learning rate 0.0003, weight decay 0.05 | 0.1026 | 0.884 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.05 | 0.1107 | 0.870 |
| usual | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1167 | 0.850 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.05 | 0.1243 | 0.820 |
| weights | convnext_tiny | 224 | variation light, learning rate 0.001, weight decay 0.01, light evened out | 0.1266 | 0.809 |
| weights | convnext_tiny | 320 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.1397 | 0.729 |
| usual | convnext_tiny | 320 | variation strong, learning rate 0.001, weight decay 0.01, smoothing 0.1, light evened out | 0.1538 | 0.716 |

### Approaches compared

The best of each approach, trained on all training pictures and scored on the same test people. `standard` is a plain network without any tuning. The held-back people had already picked **usual** before this test:

| Approach | Brier, held-back people | ROC AUC, held-back people |
|---|---|---|
| standard | 0.0740 | 0.939 |
| usual | 0.0696 | 0.948 |
| weights | 0.0709 | 0.943 |

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| standard | resnet18, 224 px | 0.082 | 0.927 | 0.890 | 0.810 | 0.531 | 0.665 | 0.826 | 0.143 | 0.923 |
| usual (learn from the pictures as they are) | convnext_tiny, 320 px | 0.074 | 0.945 | 0.931 | 0.799 | 0.528 | 0.674 | 0.825 | 0.164 | 0.962 |
| weights (mistakes on rare kinds count more) | convnext_tiny, 224 px | 0.079 | 0.928 | 0.874 | 0.797 | 0.510 | 0.645 | 0.812 | 0.144 | 0.909 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick usual.
- **Specificity** would pick standard.
- **ROC AUC** would pick usual.
- **Net benefit** would pick usual.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick standard.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick standard.
- **NPV** would pick usual.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick standard.

In use: convnext_tiny, 320 pixels, approach `usual`. Pictures with a probability of 9% or more are flagged. The cut-off aims to catch 90%.

## 5. Results

2,003 pictures of 1,495 skin spots held out of training, choosing and setting the cut-off.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.074 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.931 | 0.903 to 0.956 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.799 | 0.775 to 0.822 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.945 | 0.931 to 0.956 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.164 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.962 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.992 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.819 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.528 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.980 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.241 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.808 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.674 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.609 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.865 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.825 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Should be flagged | 363 | 27 |
| Should not | 324 | 1289 |

![ROC curve and calibration](performance.png)

### Kind by kind

The exact kind was right for 86% of pictures. ROC AUC averaged over kinds: 0.972.

| Kind | Test pictures | Flagged |
|---|---|---|
| Mole | 1344 | 17% |
| Harmless age spot or keratosis | 217 | 34% |
| Dermatofibroma | 25 | 56% |
| Blood vessel mark | 27 | 11% |
| Actinic keratosis or Bowen's disease | 70 | 93% |
| Basal cell carcinoma | 97 | 98% |
| Melanoma | 223 | 91% |

Rows are the truth, columns the model's first guess:

|  | Mole | Harmless age spot or keratosis | Dermatofibroma | Blood vessel mark | Actinic keratosis or Bowen's disease | Basal cell carcinoma | Melanoma |
|---|---|---|---|---|---|---|---|
| **Mole** | 1282 | 17 | 0 | 1 | 0 | 5 | 39 |
| **Harmless age spot or keratosis** | 30 | 168 | 1 | 0 | 1 | 2 | 15 |
| **Dermatofibroma** | 4 | 1 | 15 | 0 | 0 | 1 | 4 |
| **Blood vessel mark** | 3 | 0 | 0 | 23 | 0 | 0 | 1 |
| **Actinic keratosis or Bowen's disease** | 4 | 23 | 0 | 0 | 32 | 5 | 6 |
| **Basal cell carcinoma** | 3 | 9 | 0 | 0 | 3 | 78 | 4 |
| **Melanoma** | 80 | 17 | 3 | 0 | 3 | 2 | 118 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.85 | 0.945 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.931 | passed |
| Specificity (healthy cleared) | at least 0.65 | 0.799 | passed |
| Brier skill (0 is guessing) | at least 0.2 | 0.526 | passed |

## 7. Limits

- Nearly all photos show light skin. It has not been tested on dark skin and may miss cancers there.
- It learned from photos taken through a dermatoscope. An ordinary phone photo looks different and will give worse results.
- Photos of the same spot are kept together, but the data does not say which spots belong to one person.
- It knows seven kinds of spots. Rashes, warts, infections and rare cancers will be put into one of the seven.
- File size and brightness alone tell ill from healthy with ROC AUC 0.70 in this data. Part of the score may come from how the pictures were made, not from the illness.

## 8. Rebuild

```bash
cd ml && dvc repro photo-report@skin
```
