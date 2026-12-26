# Heart rhythm: model report

Finds every heartbeat in an ECG and marks extra beats.

Version `cb8a9eb1f4`, random forest, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [MIT-BIH Arrhythmia and Supraventricular Arrhythmia Databases (Moody and Mark 2001, Greenwald 1990)](https://physionet.org/content/svdb/1.0.0/) |
| Who | 121 half-hour heart recordings made in Boston, with every beat labelled |
| Size | 173,281 beats from 121 recordings |
| Unusual | 11% of beats |
| Fingerprint | `1c9a777066ba7763` |

| Kind | Should be marked | In the test | Marked |
|---|---|---|---|
| Usual beat | no | 60811 | 2% |
| Extra beat, upper heart | yes | 2453 | 76% |
| Extra beat, lower heart | yes | 3077 | 95% |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pieces of one recording look alike. | Whole people, or whole recordings where the data does not name people, sit on one side of the split. | The test says how it does on someone new, not on another minute of someone it knows. |
| A recording is long, and one wrong mark in it is not one wrong result. | Both limits are set together on training people, with single pieces and whole recordings counting the same. | See the two kinds of results below. |
| The first version was tested on 21 people of the first database. It caught 97% of extra beats from the lower heart but only 36% of those from the upper heart, and cleared 48% of usual recordings. | It was rejected. Those people moved to training, a second database with many upper-heart beats was added, and 28 of its recordings that no version had seen became the new test. | The gates stayed the same. |
| Everyone's heartbeat looks different on an ECG. | Every beat is compared with the usual beat of the same recording. | The model needs no picture of a normal beat that fits everybody. |

## 3. Model

The recording is cut into beats. Each one is measured by the same code in training and in the app, and judged by the model. These scores come from training people who were held back in turn:

| Algorithm | Brier | ROC AUC |
|---|---|---|
| logistic regression | 0.0500 | 0.929 |
| random forest | 0.0438 | 0.942 |
| gradient boosting | 0.0465 | 0.934 |

A beat is marked from a probability of 50%. The whole recording is flagged when 1.0% of its beats or more are marked. Both limits were set on training people.

## 4. Results

28 recordings held out of training and of every choice, scored once. Measured per beat:

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.030 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.865 | 0.815 to 0.909 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.979 | 0.968 to 0.989 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.983 | 0.974 to 0.990 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.052 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.750 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.530 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.893 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.785 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.988 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.115 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.848 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.823 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.807 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.922 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.969 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Marked | Not marked |
|---|---|---|
| Unusual | 4782 | 748 |
| Usual | 1306 | 59505 |

![ROC curve and calibration](performance.png)

### Whole recordings

- 96% of the 321 unusual test recordings were flagged.
- 87% of the 99 usual ones were cleared.
- 99.8% of all true beats were found in the first place.

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.9 | 0.983 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.865 | passed |
| Specificity (healthy cleared) | at least 0.85 | 0.979 | passed |
| Brier skill (0 is guessing) | at least 0.2 | 0.607 | passed |
| Unusual recordings that were flagged | at least 0.8 | 0.960 | passed |
| Usual recordings that were cleared | at least 0.6 | 0.869 | passed |

## 6. Limits

- Many of the people were chosen because their rhythm was unusual. In the general public more of its marks would be wrong.
- It marks single extra beats. It does not name rhythms such as atrial fibrillation, and cannot see a heart attack.
- Extra beats from the upper heart are easily missed, because they often look like usual ones that come early.
- People with a pacemaker were left out.

## 7. Rebuild

```bash
cd ml && dvc repro signal-report@arrhythmia
```
