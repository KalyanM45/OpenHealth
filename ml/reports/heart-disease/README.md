# Coronary heart disease: model report

Estimates coronary heart disease risk from cardiology work-up measurements.

Version `6ed97cd677`, logistic regression, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI Heart Disease (Cleveland)](https://archive.ics.uci.edu/ml/machine-learning-databases/heart-disease/processed.cleveland.data) |
| Who | 303 patients referred for coronary angiography at the Cleveland Clinic in the 1980s |
| Size | 303 rows |
| With the condition | 46% of rows |
| Fingerprint | `bca18ccc1521c89d` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 12 of 13 inputs differ between the groups. The clearest is Thallium heart scan.
- No clear difference on their own: Fasting blood sugar > 120 mg/dL.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Thallium heart scan | 0.53 | < 0.001 |  |  | 1% |  | chi-squared |
| Chest pain type | 0.52 | < 0.001 |  |  | 0% |  | chi-squared |
| Major vessels coloured by fluoroscopy | 0.50 | < 0.001 | 1 | 0 | 1% | 1.19 | Mann-Whitney U |
| Max heart rate achieved | 0.49 | < 0.001 | 142 | 161 | 0% | -0.54 | Mann-Whitney U |
| ST depression (oldpeak) | 0.47 | < 0.001 | 1.4 | 0.2 | 0% | 1.27 | Mann-Whitney U |
| Exercise-induced angina | 0.42 | < 0.001 |  |  | 0% |  | chi-squared |
| Peak exercise ST slope | 0.39 | < 0.001 |  |  | 0% |  | chi-squared |
| Age | 0.27 | < 0.001 | 58 | 52 | 0% | -0.21 | Mann-Whitney U |
| Sex | 0.27 | < 0.001 |  |  | 0% |  | chi-squared |
| Resting ECG | 0.18 | 0.009 |  |  | 0% |  | chi-squared |
| Resting blood pressure | 0.15 | 0.031 | 130 | 130 | 0% | 0.71 | Mann-Whitney U |
| Serum cholesterol | 0.14 | 0.038 | 249 | 234.5 | 0% | 1.14 | Mann-Whitney U |
| Fasting blood sugar > 120 mg/dL | 0.02 | 0.781 |  |  | 0% |  | chi-squared |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| The popular Kaggle copy has the labels the wrong way round. | Read the original UCI file, where 0 narrowed vessels means healthy. | Covered by a test. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 139 people in the smaller group: every algorithm, 10 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| extra trees | 11 | 0.1278 | 0.1213 | min_samples_leaf 2, max_features sqrt |
| support vector machine | 11 | 0.1298 | 0.1214 | C 3.0, gamma 0.01 |
| logistic regression | 11 | 0.1247 | 0.1243 | C 0.1 |
| gradient boosting | 11 | 0.1385 | 0.1273 | with ratios, max_iter 80, learning_rate 0.1, max_leaf_nodes 16, min_samples_leaf 20, l2_regularization 10.0 |
| random forest | 11 | 0.1297 | 0.1281 | min_samples_leaf 2, max_features sqrt |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| heart_rate_reached | Peak heart rate as a share of what is expected for the age (220 - age) |
| strain_per_beat | ST depression relative to the peak heart rate |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.003 (95% interval -0.012 to +0.007), so the simple model with standard settings is used.

People with a predicted probability of 22% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.906 | 0.872 to 0.936 |
| PR AUC | 0.898 |  |
| Sensitivity (cases caught) | 0.892 | 0.837 to 0.940 |
| Specificity (healthy cleared) | 0.652 | 0.576 to 0.724 |
| PPV (flagged people who have it) | 0.685 |  |
| NPV (cleared people who are healthy) | 0.877 |  |
| F1 | 0.775 |  |
| Accuracy | 0.762 |  |
| Brier score (0 is perfect) | 0.121 |  |
| Brier skill (0 is guessing) | 0.513 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 124 | 15 |
| Healthy | 57 | 107 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 97 | 0.910 | 0.800 | 0.792 |
| Male | 206 | 0.884 | 0.912 | 0.543 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.906 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.892 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.652 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.513 | passed |

## 7. Limits

- Everyone in the data had already been referred for angiography, so risk is overstated for the general public.
- About two thirds of the patients are men.
- In testing it caught 80% of women and 91% of men who had the condition.

## 8. Rebuild

```bash
cd ml && dvc repro report@heart-disease
```
