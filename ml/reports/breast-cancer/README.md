# Breast cancer cells: model report

Classifies breast masses as benign or malignant from fine-needle aspirate cell nuclei features.

Version `2d0b1193ac`, logistic regression, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Wisconsin Diagnostic Breast Cancer](https://archive.ics.uci.edu/ml/machine-learning-databases/breast-cancer-wisconsin/wdbc.data) |
| Who | 569 fine-needle aspirates from one Wisconsin hospital |
| Size | 569 rows |
| With the condition | 37% of rows |
| Fingerprint | `a6b4f78de4eef04f` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 19 of 22 inputs differ between the groups. The clearest is Area (worst).
- No clear difference on their own: Smoothness (standard error), Fractal dimension (mean), Texture (standard error).
- Long tails, where a log scale may help: Area (standard error), Concavity (standard error), Fractal dimension (standard error), Symmetry (standard error), Smoothness (standard error).
- Many extreme values: Area (standard error) (4%). Sick people do have extreme values, so none are removed.
- Nearly the same information: Concave points (mean) and Concave points (worst); Compactness (worst) and Concavity (worst); Texture (mean) and Texture (worst); Concavity (worst) and Concave points (worst); Compactness (mean) and Compactness (worst).
- Only 212 people in the smaller group for 22 inputs: a complex model would overfit easily.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Area (worst) | 0.94 | < 0.001 | 1303 | 547.4 | 0% | 1.86 | Mann-Whitney U |
| Concave points (worst) | 0.93 | < 0.001 | 0.182 | 0.0743 | 0% | 0.49 | Mann-Whitney U |
| Concave points (mean) | 0.93 | < 0.001 | 0.0863 | 0.0234 | 0% | 1.17 | Mann-Whitney U |
| Area (standard error) | 0.85 | < 0.001 | 58.455 | 19.63 | 0% | 5.45 | Mann-Whitney U |
| Concavity (worst) | 0.84 | < 0.001 | 0.4049 | 0.1412 | 0% | 1.15 | Mann-Whitney U |
| Compactness (mean) | 0.73 | < 0.001 | 0.1323 | 0.0753 | 0% | 1.19 | Mann-Whitney U |
| Compactness (worst) | 0.72 | < 0.001 | 0.3564 | 0.1698 | 0% | 1.47 | Mann-Whitney U |
| Concave points (standard error) | 0.58 | < 0.001 | 0.0142 | 0.0091 | 0% | 1.44 | Mann-Whitney U |
| Texture (worst) | 0.57 | < 0.001 | 28.945 | 22.82 | 0% | 0.5 | Mann-Whitney U |
| Concavity (standard error) | 0.56 | < 0.001 | 0.0371 | 0.0184 | 0% | 5.11 | Mann-Whitney U |
| Texture (mean) | 0.55 | < 0.001 | 21.46 | 17.39 | 0% | 0.65 | Mann-Whitney U |
| Smoothness (worst) | 0.51 | < 0.001 | 0.1434 | 0.1254 | 0% | 0.42 | Mann-Whitney U |
| Symmetry (worst) | 0.47 | < 0.001 | 0.3103 | 0.2687 | 0% | 1.43 | Mann-Whitney U |
| Compactness (standard error) | 0.46 | < 0.001 | 0.0286 | 0.0163 | 0% | 1.9 | Mann-Whitney U |
| Smoothness (mean) | 0.44 | < 0.001 | 0.1022 | 0.0908 | 0% | 0.46 | Mann-Whitney U |
| Symmetry (mean) | 0.40 | < 0.001 | 0.1899 | 0.1714 | 0% | 0.73 | Mann-Whitney U |
| Fractal dimension (worst) | 0.37 | < 0.001 | 0.0876 | 0.0771 | 0% | 1.66 | Mann-Whitney U |
| Fractal dimension (standard error) | 0.24 | < 0.001 | 0.0037 | 0.0028 | 0% | 3.92 | Mann-Whitney U |
| Symmetry (standard error) | 0.11 | 0.032 | 0.0177 | 0.0191 | 0% | 2.2 | Mann-Whitney U |
| Smoothness (standard error) | 0.06 | 0.235 | 0.0062 | 0.0065 | 0% | 2.31 | Mann-Whitney U |
| Fractal dimension (mean) | 0.03 | 0.563 | 0.0616 | 0.0615 | 0% | 1.3 | Mann-Whitney U |
| Texture (standard error) | 0.02 | 0.644 | 1.1025 | 1.108 | 0% | 1.65 | Mann-Whitney U |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| Radius, perimeter and area measure nearly the same thing (rank correlation of 0.93 or more). | Left out 8 of the 30 columns, each at least 0.93 correlated with one that stays. | A shorter form that asks for 22 values. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 5 pairs of inputs say nearly the same, so dropping one of each is tried.
- 5 inputs have long tails, so a log scale is tried.
- 1 inputs have many extreme values, so pulling them in and robust scaling are tried.
- 212 people in the smaller group: every algorithm, 16 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| support vector machine | 17 | 0.0251 | 0.0192 | with ratios, log scale for long tails, extremes pulled in, robust scaling, C 3.0, gamma scale |
| logistic regression | 17 | 0.0232 | 0.0214 | repeats dropped, log scale for long tails, extremes pulled in, robust scaling, C 3.0 |
| gradient boosting | 17 | 0.0297 | 0.0256 | with ratios, repeats dropped, max_iter 160, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 1.0 |
| extra trees | 17 | 0.0469 | 0.0280 | log scale for long tails, min_samples_leaf 2, max_features 1.0 |
| random forest | 17 | 0.0354 | 0.0353 | log scale for long tails, min_samples_leaf 2, max_features 1.0 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| texture_spread | Largest texture against the average |
| dent_spread | The same for dents in the outline |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.001 (95% interval -0.004 to +0.001), so the simple model with standard settings is used.

People with a predicted probability of 71% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.994 | 0.988 to 0.998 |
| PR AUC | 0.993 |  |
| Sensitivity (cases caught) | 0.920 | 0.881 to 0.953 |
| Specificity (healthy cleared) | 0.997 | 0.992 to 1.000 |
| PPV (flagged people who have it) | 0.995 |  |
| NPV (cleared people who are healthy) | 0.954 |  |
| F1 | 0.956 |  |
| Accuracy | 0.968 |  |
| Brier score (0 is perfect) | 0.023 |  |
| Brier skill (0 is guessing) | 0.900 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 195 | 17 |
| Healthy | 1 | 356 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.994 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.920 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.997 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.900 | passed |

## 7. Limits

- Measurements come from one lab's image software; other software may produce shifted values.

## 8. Rebuild

```bash
cd ml && dvc repro report@breast-cancer
```
