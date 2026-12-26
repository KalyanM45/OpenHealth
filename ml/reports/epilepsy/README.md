# Seizure in a brain recording: model report

Reads one channel of an EEG second by second and marks the ones that look like a seizure.

Version `90a3065551`, random forest, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Epileptic seizure EEG (Andrzejak et al. 2001)](https://doi.org/10.1103/PhysRevE.64.061907) |
| Who | 500 short recordings from 10 people in Bonn, Germany: 5 healthy, 5 with epilepsy |
| Size | 11,500 seconds from 500 recordings |
| Unusual | 20% of seconds |
| Fingerprint | `be694ceeae69166a` |

| Kind | Should be marked | In the test | Marked |
|---|---|---|---|
| No seizure | no | 1840 | 0% |
| Seizure | yes | 460 | 97% |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pieces of one recording look alike. | Whole people, or whole recordings where the data does not name people, sit on one side of the split. | The test says how it does on someone new, not on another minute of someone it knows. |
| A recording is long, and one wrong mark in it is not one wrong result. | Both limits are set together on training people, with single pieces and whole recordings counting the same. | See the two kinds of results below. |
| The data does not say which of its 500 recordings belong to one of its 10 people. | Whole recordings are kept on one side, and the problem is named under the limits. | The near-perfect result will not hold for new people. The model shows how the method works, not how good it is. |

## 3. Model

The recording is cut into seconds. Each one is measured by the same code in training and in the app, and judged by the model. These scores come from training people who were held back in turn:

| Algorithm | Brier | ROC AUC |
|---|---|---|
| logistic regression | 0.0237 | 0.987 |
| random forest | 0.0129 | 0.998 |
| gradient boosting | 0.0142 | 0.997 |

A second is marked from a probability of 51%. The whole recording is flagged when 30.0% of its seconds or more are marked. Both limits were set on training people.

## 4. Results

100 recordings held out of training and of every choice, scored once. Measured per second:

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.006 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.965 | 0.884 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 1.000 | 1.000 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 1.000 | 0.999 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.193 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 2.671 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.015 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.999 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 1.000 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.991 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.024 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.972 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.982 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.978 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.983 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.993 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Marked | Not marked |
|---|---|---|
| Unusual | 444 | 16 |
| Usual | 0 | 1840 |

![ROC curve and calibration](performance.png)

### Whole recordings

- 100% of the 20 unusual test recordings were flagged.
- 100% of the 80 usual ones were cleared.
- 100.0% of all true seconds were found in the first place.

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 1.000 | passed |
| Sensitivity (cases caught) | at least 0.85 | 0.965 | passed |
| Specificity (healthy cleared) | at least 0.8 | 1.000 | passed |
| Brier skill (0 is guessing) | at least 0.3 | 0.964 | passed |
| Unusual recordings that were flagged | at least 0.85 | 1.000 | passed |
| Usual recordings that were cleared | at least 0.8 | 1.000 | passed |

## 6. Limits

- Only 10 people, and the data does not say who is who. The same people are in training and test, so new people will do worse.
- The seizures were recorded with electrodes inside the skull. A normal EEG from the scalp is weaker and noisier.
- Recordings with movement or a loose electrode were removed from the data, and may be mistaken for a seizure.

## 7. Rebuild

```bash
cd ml && dvc repro signal-report@epilepsy
```
