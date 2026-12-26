# Spine conditions: model report

Checks the angles of the lower back and pelvis, measured on an X-ray, for a slipped disc or vertebra.

Version `77b8df7e8a`, random forest, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI Vertebral Column](https://archive.ics.uci.edu/static/public/212/vertebral+column.zip) |
| Who | 310 orthopaedic patients in Lyon, France: 100 with a normal spine, 60 with a slipped disc, 150 with a slipped vertebra |
| Size | 310 rows |
| With the condition | 68% of rows |
| Fingerprint | `011862c0e63d0083` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 6 of 6 inputs differ between the groups. The clearest is Slip of the lowest vertebra.
- Long tails, where a log scale may help: Slip of the lowest vertebra.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Slip of the lowest vertebra | 0.73 | < 0.001 | 31.945 | 1.155 | 0% | 4.32 | Mann-Whitney U |
| Pelvic incidence | 0.45 | < 0.001 | 65.275 | 50.125 | 0% | 0.52 | Mann-Whitney U |
| Pelvic radius | 0.44 | < 0.001 | 115.65 | 123.875 | 0% | -0.18 | Mann-Whitney U |
| Pelvic tilt | 0.40 | < 0.001 | 18.795 | 13.485 | 0% | 0.68 | Mann-Whitney U |
| Lumbar lordosis | 0.39 | < 0.001 | 56.15 | 42.64 | 0% | 0.6 | Mann-Whitney U |
| Sacral slope | 0.27 | < 0.001 | 44.64 | 37.06 | 0% | 0.79 | Mann-Whitney U |

Separation runs from 0 (the groups look the same) to 1 (no overlap for numbers, a perfect match for choices). P-values are adjusted for testing many inputs (Benjamini-Hochberg).

![Rank correlation between inputs](data/correlation.png)

## 3. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Some values are missing. | Filled with the median of the training folds. Rows are never dropped, and the form asks for every value. | The filling is learned inside each fold, so test people never influence it. |
| Every dataset is difficult in its own way (gaps, long tails, extreme values, uneven groups). | The playbook looks at each one, chooses what to try, and tunes it. Its rules come from experiments on these datasets. | Its model goes live only if it clearly beats a simple one on unseen people. The Model section shows the outcome. |
| Some inputs show no clear difference between the groups. | Kept. A test looks at one input at a time, and removing inputs after looking at all people would leak the answer. | The model can still ignore them. |
| The slip of the lowest vertebra has a very long tail. | Kept it as measured. It can be negative, so a log scale does not fit. | Tree models handle the tail without help. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 inputs have long tails, so a log scale is tried.
- 100 people in the smaller group: every algorithm, 10 settings each.

| Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|
| logistic regression | 11 | 0.1075 | 0.1004 | with ratios, C 3.0 |
| support vector machine | 11 | 0.1062 | 0.1041 | with ratios, C 10.0, gamma 0.01 |
| random forest | 11 | 0.1045 | 0.1045 | standard |
| extra trees | 11 | 0.1486 | 0.1063 | log scale for long tails, min_samples_leaf 5, max_features 1.0 |
| gradient boosting | 11 | 0.1155 | 0.1135 | log scale for long tails, max_iter 80, learning_rate 0.06, max_leaf_nodes 8, min_samples_leaf 20, l2_regularization 1.0 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| lordosis_mismatch | Pelvic incidence minus lumbar lordosis, which surgeons use to judge balance |
| tilt_share | Share of the pelvic angle that comes from tilting |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: ROC AUC changed by -0.004 (95% interval -0.017 to +0.009), so the simple model with standard settings is used.

People with a predicted probability of 49% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval |
|---|---|---|
| ROC AUC | 0.927 | 0.899 to 0.954 |
| PR AUC | 0.967 |  |
| Sensitivity (cases caught) | 0.895 | 0.853 to 0.935 |
| Specificity (healthy cleared) | 0.760 | 0.670 to 0.842 |
| PPV (flagged people who have it) | 0.887 |  |
| NPV (cleared people who are healthy) | 0.775 |  |
| F1 | 0.891 |  |
| Accuracy | 0.852 |  |
| Brier score (0 is perfect) | 0.106 |  |
| Brier skill (0 is guessing) | 0.514 |  |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 188 | 22 |
| Healthy | 24 | 76 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.927 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.895 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.760 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.514 | passed |

## 7. Limits

- Two thirds of the patients had a spine problem, so it flags more often than it should in the general public.
- It says that the shape is unusual, not which problem it is.

## 8. Rebuild

```bash
cd ml && dvc repro report@spine
```
