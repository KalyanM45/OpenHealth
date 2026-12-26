# Hepatitis C: model report

Looks for signs of hepatitis C liver damage in routine blood tests.

Version `9d67281a00`, gradient boosting, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI HCV data](https://archive.ics.uci.edu/static/public/571/hcv+data.zip) |
| Who | 533 blood donors and 75 patients with hepatitis C, at one hospital in Germany |
| Size | 608 rows |
| With the condition | 12% of rows |
| Fingerprint | `c1c03070b5f7f62a` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 9 of 12 inputs differ between the groups. The clearest is AST.
- No clear difference on their own: Total protein, Age, Sex.
- Missing much more often in one group, so a gap itself hints at the answer: Alkaline phosphatase.
- Long tails, where a log scale may help: AST, GGT, Bilirubin, Alkaline phosphatase, Creatinine, ALT.
- Many extreme values: AST (7%), GGT (5%), Bilirubin (4%), ALT (3%). Sick people do have extreme values, so none are removed.
- Only 75 people in the smaller group for 12 inputs: a complex model would overfit easily.
- The groups are very uneven, so accuracy alone would look good even for a useless model.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| AST | 0.89 | < 0.001 | 68.9 | 24.8 | 0% | 5.14 | Mann-Whitney U |
| GGT | 0.73 | < 0.001 | 65.6 | 21.4 | 0% | 6.11 | Mann-Whitney U |
| Bilirubin | 0.67 | < 0.001 | 14 | 6.9 | 0% | 8.35 | Mann-Whitney U |
| Cholesterol | 0.49 | < 0.001 | 4.38 | 5.405 | 2% | 0.4 | Mann-Whitney U |
| Alkaline phosphatase | 0.39 | < 0.001 | 41.6 | 66.7 | 3% | 4.88 | Mann-Whitney U |
| Cholinesterase | 0.28 | < 0.001 | 7.1 | 8.35 | 0% | -0.16 | Mann-Whitney U |
| Albumin | 0.27 | < 0.001 | 39.5 | 42.2 | 0% | 0.29 | Mann-Whitney U |
| Creatinine | 0.22 | 0.003 | 70.9 | 78 | 0% | 15.36 | Mann-Whitney U |
| ALT | 0.21 | 0.006 | 14.95 | 23.1 | 0% | 4.18 | Mann-Whitney U |
| Total protein | 0.14 | 0.064 | 72.9 | 72.2 | 0% | -0.4 | Mann-Whitney U |
| Age | 0.09 | 0.206 | 49 | 47 | 0% | 0.25 | Mann-Whitney U |
| Sex | 0.07 | 0.097 |  |  | 0% |  | chi-squared |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| Alkaline phosphatase is missing in 18 of 75 patients and in no healthy donor, so a gap could give the answer away. | Scored only the people who have the value, over five repeats of cross-validation. | ROC AUC stayed at 0.99, so the model does not rely on the gap. |
| Seven people are labelled "suspect blood donor". | Left them out, because they are neither healthy nor diagnosed. | 608 people remain. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 6 inputs have long tails, so a log scale is tried.
- 4 inputs have many extreme values, so pulling them in and robust scaling are tried.
- The groups are uneven. The cut-off handles that, so probabilities are left undistorted by weights.
- 75 people in the smaller group: every algorithm, 10 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| gradient boosting | 11 | 0.0155 | 0.0149 | with ratios, extremes pulled in, max_iter 160, learning_rate 0.1, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 0.0 |
| support vector machine | 11 | 0.0260 | 0.0170 | with ratios, log scale for long tails, robust scaling, C 10.0, gamma 0.01 |
| logistic regression | 11 | 0.0347 | 0.0222 | with ratios, log scale for long tails, robust scaling, C 3.0 |
| extra trees | 11 | 0.0561 | 0.0227 | log scale for long tails, min_samples_leaf 2, max_features 1.0 |
| random forest | 11 | 0.0294 | 0.0258 | min_samples_leaf 2, max_features sqrt |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| ast_alt | The De Ritis ratio, which rises with scarring |
| globulin | Total protein minus albumin, raised in long-term infection |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.016 (95% interval -0.042 to +0.001), so the simple model with standard settings is used.

People with a predicted probability of 37% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.992 | 0.984 to 0.998 |
| PR AUC | 0.967 |  |
| Sensitivity (cases caught) | 0.907 | 0.841 to 0.971 |
| Specificity (healthy cleared) | 0.991 | 0.981 to 0.998 |
| PPV (flagged people who have it) | 0.931 |  |
| NPV (cleared people who are healthy) | 0.987 |  |
| F1 | 0.919 |  |
| Accuracy | 0.980 |  |
| Brier score (0 is perfect) | 0.017 |  |
| Brier skill (0 is guessing) | 0.847 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 68 | 7 |
| Healthy | 5 | 528 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 237 | 0.995 | 0.864 | 0.995 |
| Male | 371 | 0.990 | 0.924 | 0.987 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.992 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.907 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.991 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.847 | passed |

## 7. Limits

- The healthy people are blood donors, fitter than average. Other liver problems may be flagged as hepatitis C.
- Only 75 people in the data have the disease.
- In testing it caught 86% of women and 92% of men who had the condition.

## 8. Rebuild

```bash
cd ml && dvc repro report@hepatitis-c
```
