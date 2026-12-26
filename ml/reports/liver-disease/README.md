# Liver disease: model report

Flags likely liver disease from a liver function test panel.

Version `55f2e9f4ea`, logistic regression, **failed its quality gates, so it is switched off in the app**.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Indian Liver Patient Dataset](https://archive.ics.uci.edu/ml/machine-learning-databases/00225/Indian%20Liver%20Patient%20Dataset%20(ILPD).csv) |
| Who | 583 patients from Andhra Pradesh, India, 71% of them with liver disease |
| Size | 570 rows |
| With the condition | 71% of rows |
| Fingerprint | `501172bcab2ed42d` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 8 of 10 inputs differ between the groups. The clearest is Total bilirubin.
- No clear difference on their own: Sex, Total proteins.
- Long tails, where a log scale may help: Total bilirubin, AST (SGOT), Direct bilirubin, ALT (SGPT), Alkaline phosphatase (ALP).
- Many extreme values: Total bilirubin (10%), AST (SGOT) (7%), Direct bilirubin (9%), ALT (SGPT) (8%), Alkaline phosphatase (ALP) (6%). Sick people do have extreme values, so none are removed.
- Nearly the same information: Total bilirubin and Direct bilirubin.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Total bilirubin | 0.40 | < 0.001 | 1.4 | 0.8 | 0% | 4.87 | Mann-Whitney U |
| AST (SGOT) | 0.40 | < 0.001 | 51 | 29 | 0% | 10.56 | Mann-Whitney U |
| Direct bilirubin | 0.39 | < 0.001 | 0.5 | 0.2 | 0% | 3.19 | Mann-Whitney U |
| ALT (SGPT) | 0.37 | < 0.001 | 40.5 | 27 | 0% | 6.7 | Mann-Whitney U |
| Alkaline phosphatase (ALP) | 0.35 | < 0.001 | 229 | 186.5 | 0% | 3.73 | Mann-Whitney U |
| Albumin / globulin ratio | 0.25 | < 0.001 | 0.9 | 1 | 1% | 1.0 | Mann-Whitney U |
| Albumin | 0.22 | < 0.001 | 3 | 3.45 | 0% | -0.06 | Mann-Whitney U |
| Age | 0.17 | 0.003 | 46 | 41 | 0% | -0.05 | Mann-Whitney U |
| Sex | 0.07 | 0.086 |  |  | 0% |  | chi-squared |
| Total proteins | 0.04 | 0.398 | 6.6 | 6.65 | 0% | -0.31 | Mann-Whitney U |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| Some rows are exact copies. | Dropped them, because a copy in both training and test would make the result look better than it is. | The model still cannot tell enough healthy people apart and fails its gate. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 pairs of inputs say nearly the same, so dropping one of each is tried.
- 5 inputs have long tails, so a log scale is tried.
- 5 inputs have many extreme values, so pulling them in and robust scaling are tried.
- The groups are uneven. The cut-off handles that, so probabilities are left undistorted by weights.
- 164 people in the smaller group: every algorithm, 16 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| logistic regression | 17 | 0.1737 | 0.1725 | with ratios, repeats dropped, robust scaling, C 0.03 |
| extra trees | 17 | 0.1771 | 0.1746 | with ratios, log scale for long tails, min_samples_leaf 5, max_features 0.5 |
| random forest | 17 | 0.1779 | 0.1751 | extremes pulled in, min_samples_leaf 10, max_features sqrt |
| gradient boosting | 17 | 0.1895 | 0.1755 | log scale for long tails, extremes pulled in, max_iter 40, learning_rate 0.06, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| support vector machine | 17 | 0.1963 | 0.1886 | log scale for long tails, robust scaling, C 10.0, gamma 0.03 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| ast_alt | The De Ritis ratio, which helps tell causes of liver damage apart |
| direct_share | Share of bilirubin already processed by the liver |
| globulin | Total protein minus albumin |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.008 (95% interval -0.018 to +0.000), so the simple model with standard settings is used.

People with a predicted probability of 52% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.744 | 0.698 to 0.783 |
| PR AUC | 0.890 |  |
| Sensitivity (cases caught) | 0.887 | 0.854 to 0.918 |
| Specificity (healthy cleared) | 0.226 | 0.160 to 0.290 |
| PPV (flagged people who have it) | 0.739 |  |
| NPV (cleared people who are healthy) | 0.446 |  |
| F1 | 0.806 |  |
| Accuracy | 0.697 |  |
| Brier score (0 is perfect) | 0.174 |  |
| Brier skill (0 is guessing) | 0.148 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 360 | 46 |
| Healthy | 127 | 37 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Male | 430 | 0.773 | 0.933 | 0.191 |
| Female | 140 | 0.638 | 0.725 | 0.306 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.744 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.887 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.226 | **failed** |
| Brier skill (0 is guessing) | at least 0.0 | 0.148 | passed |

## 7. Limits

- Liver patients outnumber controls, so healthy people are often flagged.
- Only about a quarter of the patients are women.
- In testing it caught 73% of women and 93% of men who had the condition.

## 8. Rebuild

```bash
cd ml && dvc repro report@liver-disease
```
