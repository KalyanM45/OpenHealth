# Parkinson's disease: model report

Looks for signs of Parkinson's disease in measurements of a held 'aah'.

Version `9d2ec7b158`, logistic regression, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Parkinson Dataset with Replicated Acoustic Features (Naranjo et al. 2016)](https://archive.ics.uci.edu/static/public/489/parkinson+dataset+with+replicated+acoustic+features.zip) |
| Who | 240 voice recordings of 80 people aged over 50 in Spain, half of them with Parkinson's disease |
| Size | 240 rows from 80 people |
| With the condition | 50% of rows |
| Fingerprint | `44c55c6e88dbf695` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 2 of 8 inputs differ between the groups. The clearest is Harmonics-to-noise ratio, 0 to 3500 Hz.
- No clear difference on their own: Jitter, Shimmer, Pitch period entropy, Recurrence period density entropy, Sex, Detrended fluctuation analysis.
- Long tails, where a log scale may help: Jitter, Shimmer.
- Many extreme values: Shimmer (2%). Sick people do have extreme values, so none are removed.
- Only 40 people in the smaller group for 8 inputs: a complex model would overfit easily.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Harmonics-to-noise ratio, 0 to 3500 Hz | 0.72 | < 0.001 | 71.813 | 89.5077 | 0% | -0.25 | Mann-Whitney U |
| Glottal-to-noise ratio | 0.41 | 0.006 | 0.9052 | 0.9288 | 0% | 0.22 | Mann-Whitney U |
| Jitter | 0.28 | 0.063 | 0.5898 | 0.4108 | 0% | 7.18 | Mann-Whitney U |
| Shimmer | 0.28 | 0.063 | 0.0369 | 0.0298 | 0% | 2.97 | Mann-Whitney U |
| Pitch period entropy | 0.14 | 0.474 | 0.2449 | 0.2327 | 0% | 0.68 | Mann-Whitney U |
| Recurrence period density entropy | 0.09 | 0.569 | 0.3108 | 0.3004 | 0% | 0.52 | Mann-Whitney U |
| Sex | 0.08 | 0.569 |  |  | 0% |  | chi-squared |
| Detrended fluctuation analysis | 0.04 | 0.754 | 0.625 | 0.5937 | 0% | 0.14 | Mann-Whitney U |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| There are several ways to deal with a smaller group, and no way to know beforehand which one suits a dataset. | Each approach gets every algorithm and the same tuning. Probabilities are put back to the real share of ill people. | The best of each approach is compared on the same unseen people, with every measure. |
| Accuracy looks good for a model that clears everyone when an illness is rare. | The cut-off is set to catch at least 90% of cases and never above 50%, and the Brier score of the probability picks the model. All measures are logged. | The Results section says what each measure is for. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| The Oxford data used before has only 8 healthy people, and its model failed the gate with a ROC AUC of 0.66. | Replaced it with 80 people from Spain, 40 of them healthy, recorded three times each. | Enough healthy people to measure how often they are flagged. The gate stayed the same. |
| There are 44 voice measurements for 80 people, and many say the same thing. | Kept one or two of each kind, chosen by what they measure and before looking at results. | A form with 8 values. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- 2 inputs have long tails, so a log scale is tried.
- 1 inputs have many extreme values, so pulling them in and robust scaling are tried.
- Only 40 people in the smaller group: simple models and a very small search.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| usual | logistic regression | 7 | 0.1523 | 0.1520 | log scale for long tails, C 0.3 |
| usual | random forest | 7 | 0.1775 | 0.1718 | log scale for long tails, extremes pulled in, min_samples_leaf 10, max_features 0.5 |
| usual | gradient boosting | 1 | 0.1813 | 0.1813 | standard |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

**Did it pay off?** On unseen people the playbook's choice made no clear difference: the Brier score improved by -0.0023 (95% interval -0.0068 to +0.0026) and ROC AUC changed by -0.004, so the simple model with standard settings is used.

People with a predicted probability of 29% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation, each person kept in a single fold.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.176 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.883 | 0.798 to 0.957 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.525 | 0.392 to 0.658 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.819 | 0.737 to 0.895 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.345 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.728 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.995 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.830 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.650 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.818 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.527 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.824 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.749 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.437 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.704 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.704 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 106 | 14 |
| Healthy | 57 | 63 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 96 | 0.881 | 0.929 | 0.574 |
| Male | 144 | 0.779 | 0.859 | 0.485 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.819 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.883 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.525 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.298 | passed |

## 7. Limits

- Half the people in the data were ill, far more than in real life, so healthy people are flagged too often.
- Eighty people are few. A cold, smoking or another voice problem was not tested.
- In testing it caught 93% of women and 86% of men who had the condition.

## 8. Rebuild

```bash
cd ml && dvc repro report@parkinsons
```
