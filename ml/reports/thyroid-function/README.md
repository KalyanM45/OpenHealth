# Underactive thyroid: model report

Looks for an underactive thyroid in hormone tests.

Version `aad946348d`, gradient boosting, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI Thyroid Disease (Garavan Institute)](https://archive.ics.uci.edu/static/public/102/thyroid+disease.zip) |
| Who | about 3,700 thyroid tests from a Sydney hospital in the 1980s, 8% of them with an underactive thyroid |
| Size | 3,686 rows |
| With the condition | 8% of rows |
| Fingerprint | `a7442fcb5bd2f19f` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 8 of 10 inputs differ between the groups. The clearest is TSH.
- No clear difference on their own: Had thyroid surgery, Age.
- Often missing: TSH (8%), Free T4 index (8%), Total T3 (19%), T4 uptake (8%).
- Long tails, where a log scale may help: TSH.
- Many extreme values: TSH (7%). Sick people do have extreme values, so none are removed.
- The groups are very uneven, so accuracy alone would look good even for a useless model.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| TSH | 0.97 | < 0.001 | 12 | 1.2 | 8% | 13.88 | Mann-Whitney U |
| Free T4 index | 0.64 | < 0.001 | 77.5 | 108.5 | 8% | 1.35 | Mann-Whitney U |
| Total T4 | 0.58 | < 0.001 | 76.5 | 105 | 4% | 1.27 | Mann-Whitney U |
| Total T3 | 0.40 | < 0.001 | 1.5 | 2 | 19% | 1.73 | Mann-Whitney U |
| T4 uptake | 0.10 | 0.007 | 1.01 | 0.97 | 8% | 1.23 | Mann-Whitney U |
| Takes thyroxine | 0.08 | < 0.001 |  |  | 0% |  | chi-squared |
| Sex | 0.06 | 0.002 |  |  | 4% |  | chi-squared |
| Pregnant | 0.03 | 0.025 |  |  | 0% |  | chi-squared |
| Had thyroid surgery | 0.01 | 0.484 |  |  | 0% |  | chi-squared |
| Age | 0.00 | 0.960 | 55 | 54 | 0% | -0.22 | Mann-Whitney U |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| One person is recorded as 455 years old. | Treated the age as missing. | The rest of that person's values are still used. |
| The diagnosis was largely made from the same hormone levels the model reads. | Kept the model and said so under its limits. | Read the very high score as agreement with the lab's rules, not as an early warning. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 inputs have long tails, so a log scale is tried.
- 1 inputs have many extreme values, so pulling them in and robust scaling are tried.
- 4 inputs are often missing, so marking the gaps is tried as well as filling them.
- The groups are uneven. The cut-off handles that, so probabilities are left undistorted by weights.
- 291 people in the smaller group: every algorithm, 16 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| random forest | 17 | 0.0073 | 0.0029 | log scale for long tails, extremes pulled in, gaps marked, min_samples_leaf 2, max_features 1.0 |
| gradient boosting | 17 | 0.0048 | 0.0033 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| extra trees | 17 | 0.0314 | 0.0049 | log scale for long tails, extremes pulled in, gaps marked, min_samples_leaf 2, max_features 1.0 |
| support vector machine | 17 | 0.0147 | 0.0091 | with ratios, log scale for long tails, C 1.0, gamma scale |
| logistic regression | 17 | 0.0298 | 0.0128 | with ratios, log scale for long tails, C 3.0 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| tsh_t4 | TSH relative to T4: they move in opposite directions when the thyroid fails |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.003 (95% interval -0.008 to +0.001), so the simple model with standard settings is used.

People with a predicted probability of 85% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.999 | 0.998 to 1.000 |
| PR AUC | 0.975 |  |
| Sensitivity (cases caught) | 0.883 | 0.847 to 0.920 |
| Specificity (healthy cleared) | 0.999 | 0.998 to 1.000 |
| PPV (flagged people who have it) | 0.985 |  |
| NPV (cleared people who are healthy) | 0.990 |  |
| F1 | 0.931 |  |
| Accuracy | 0.990 |  |
| Brier score (0 is perfect) | 0.005 |  |
| Brier skill (0 is guessing) | 0.930 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 257 | 34 |
| Healthy | 4 | 3391 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 2401 | 0.999 | 0.879 | 0.999 |
| Male | 1136 | 0.999 | 0.892 | 0.999 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.999 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.883 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.999 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.930 | passed |

## 7. Limits

- The diagnoses were largely based on the same hormone levels, so these results look better than they are.
- It looks for an underactive thyroid only, not an overactive one.
- Some people may appear more than once; the data does not say.

## 8. Rebuild

```bash
cd ml && dvc repro report@thyroid-function
```
