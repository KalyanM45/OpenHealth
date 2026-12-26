# Diabetes: model report

Predicts type 2 diabetes from routine metabolic measurements.

Version `21b2542644`, random forest, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Pima Indians Diabetes (OpenML 37)](https://www.openml.org/data/download/37/dataset_37_diabetes.arff) |
| Who | 768 women aged 21 or over of Pima heritage, near Phoenix, Arizona |
| Size | 768 rows |
| With the condition | 35% of rows |
| Fingerprint | `910befae750fbbf5` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 8 of 8 inputs differ between the groups. The clearest is Plasma glucose (2h OGTT).
- Often missing: 2-hour serum insulin (49%), Triceps skin fold (30%).
- Long tails, where a log scale may help: 2-hour serum insulin.
- Many extreme values: 2-hour serum insulin (2%). Sick people do have extreme values, so none are removed.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Plasma glucose (2h OGTT) | 0.59 | < 0.001 | 140 | 107 | 1% | 0.53 | Mann-Whitney U |
| 2-hour serum insulin | 0.46 | < 0.001 | 169.5 | 102.5 | 49% | 2.17 | Mann-Whitney U |
| Age | 0.37 | < 0.001 | 36 | 27 | 0% | 1.13 | Mann-Whitney U |
| BMI | 0.37 | < 0.001 | 34.3 | 30.1 | 1% | 0.59 | Mann-Whitney U |
| Triceps skin fold | 0.33 | < 0.001 | 32 | 27 | 30% | 0.69 | Mann-Whitney U |
| Pregnancies | 0.24 | < 0.001 | 4 | 2 | 0% | 0.9 | Mann-Whitney U |
| Diastolic blood pressure | 0.21 | < 0.001 | 74.5 | 70 | 5% | 0.13 | Mann-Whitney U |
| Diabetes pedigree function | 0.21 | < 0.001 | 0.449 | 0.336 | 0% | 1.92 | Mann-Whitney U |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| Blood pressure, BMI, glucose, skin fold and insulin are sometimes 0, which is impossible in a living person. | Treated 0 as missing. | About half of the insulin values turn out to be missing. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 inputs have long tails, so a log scale is tried.
- 2 inputs are often missing, so marking the gaps is tried as well as filling them.
- 268 people in the smaller group: every algorithm, 16 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| random forest | 17 | 0.1559 | 0.1545 | with ratios, min_samples_leaf 10, max_features 0.5 |
| extra trees | 17 | 0.1692 | 0.1546 | with ratios, min_samples_leaf 10, max_features 1.0 |
| gradient boosting | 17 | 0.1598 | 0.1547 | with ratios, gaps marked, max_iter 80, learning_rate 0.06, max_leaf_nodes 4, min_samples_leaf 40, l2_regularization 0.0 |
| support vector machine | 17 | 0.1658 | 0.1559 | with ratios, log scale for long tails, C 3.0, gamma 0.01 |
| logistic regression | 17 | 0.1567 | 0.1559 | with ratios, log scale for long tails, C 1.0 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| insulin_resistance | Glucose times insulin, the core of the HOMA-IR index |
| glucose_bmi | High sugar matters more with high body weight |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.005 (95% interval -0.013 to +0.004), so the simple model with standard settings is used.

People with a predicted probability of 23% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.829 | 0.799 to 0.857 |
| PR AUC | 0.702 |  |
| Sensitivity (cases caught) | 0.892 | 0.854 to 0.929 |
| Specificity (healthy cleared) | 0.560 | 0.517 to 0.604 |
| PPV (flagged people who have it) | 0.521 |  |
| NPV (cleared people who are healthy) | 0.906 |  |
| F1 | 0.657 |  |
| Accuracy | 0.676 |  |
| Brier score (0 is perfect) | 0.160 |  |
| Brier skill (0 is guessing) | 0.298 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 239 | 29 |
| Healthy | 220 | 280 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.829 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.892 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.560 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.298 | passed |

## 7. Limits

- Only women of one community with unusually high diabetes rates are represented. Do not rely on it for anyone else.
- Insulin is missing for about half of the records and is filled with the median.

## 8. Rebuild

```bash
cd ml && dvc repro report@diabetes
```
