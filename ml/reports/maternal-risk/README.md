# Pregnancy risk: model report

Looks for signs of a high-risk pregnancy in six simple measurements.

Version `b312ed0fc6`, gradient boosting, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI Maternal Health Risk](https://archive.ics.uci.edu/static/public/863/maternal+health+risk.zip) |
| Who | 452 different records of pregnant women from rural Bangladesh |
| Size | 452 rows |
| With the condition | 25% of rows |
| Fingerprint | `3e950c3957f8a67c` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 6 of 6 inputs differ between the groups. The clearest is Blood sugar.
- Long tails, where a log scale may help: Blood sugar.
- Many extreme values: Blood sugar (15%), Temperature (22%). Sick people do have extreme values, so none are removed.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Blood sugar | 0.64 | < 0.001 | 11 | 7.1 | 0% | 2.26 | Mann-Whitney U |
| Upper blood pressure | 0.35 | < 0.001 | 120 | 120 | 0% | -0.17 | Mann-Whitney U |
| Lower blood pressure | 0.30 | < 0.001 | 80 | 75 | 0% | -0.03 | Mann-Whitney U |
| Age | 0.29 | < 0.001 | 33.5 | 23 | 0% | 0.92 | Mann-Whitney U |
| Resting heart rate | 0.23 | < 0.001 | 77 | 75 | 0% | 0.04 | Mann-Whitney U |
| Temperature | 0.21 | < 0.001 | 36.7 | 36.7 | 0% | 1.77 | Mann-Whitney U |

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
| 562 of the 1,014 rows are exact copies. | Dropped them. | The ROC AUC of a quick check falls from 0.97 to 0.94, because copies no longer sit in training and test. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 inputs have long tails, so a log scale is tried.
- 2 inputs have many extreme values, so pulling them in and robust scaling are tried.
- The smaller group is 25% of people, so 4 ways of evening out the groups compete with the usual approach. Each gets the same algorithms and settings.
- 112 people in the smaller group: every algorithm, 10 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| blends | gradient boosting | 11 | 0.0795 | 0.0744 | max_iter 160, learning_rate 0.06, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 10.0 |
| usual | gradient boosting | 11 | 0.0802 | 0.0769 | extremes pulled in, max_iter 160, learning_rate 0.03, max_leaf_nodes 4, min_samples_leaf 10, l2_regularization 0.0 |
| copies | gradient boosting | 11 | 0.0819 | 0.0785 | extremes pulled in, max_iter 160, learning_rate 0.03, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 10.0 |
| usual | random forest | 11 | 0.0806 | 0.0787 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| weights | gradient boosting | 11 | 0.0799 | 0.0793 | with ratios, log scale for long tails, extremes pulled in, max_iter 80, learning_rate 0.06, max_leaf_nodes 8, min_samples_leaf 20, l2_regularization 1.0 |
| thinned | gradient boosting | 11 | 0.0818 | 0.0798 | log scale for long tails, max_iter 40, learning_rate 0.06, max_leaf_nodes 8, min_samples_leaf 10, l2_regularization 0.0 |
| copies | random forest | 11 | 0.0872 | 0.0820 | log scale for long tails, extremes pulled in, min_samples_leaf 10, max_features 0.5 |
| usual | extra trees | 11 | 0.0909 | 0.0836 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| thinned | random forest | 11 | 0.0863 | 0.0839 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| copies | extra trees | 11 | 0.0957 | 0.0840 | with ratios, min_samples_leaf 10, max_features 1.0 |
| blends | extra trees | 11 | 0.0967 | 0.0853 | with ratios, min_samples_leaf 10, max_features 1.0 |
| weights | random forest | 11 | 0.0891 | 0.0854 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| blends | random forest | 11 | 0.0892 | 0.0861 | log scale for long tails, extremes pulled in, min_samples_leaf 10, max_features 0.5 |
| weights | extra trees | 11 | 0.1010 | 0.0901 | with ratios, min_samples_leaf 10, max_features 1.0 |
| usual | support vector machine | 11 | 0.0904 | 0.0902 | extremes pulled in, C 1.0, gamma scale |
| thinned | extra trees | 11 | 0.1063 | 0.0919 | extremes pulled in, min_samples_leaf 2, max_features 1.0 |
| copies | support vector machine | 11 | 0.0933 | 0.0930 | extremes pulled in, C 1.0, gamma scale |
| blends | support vector machine | 11 | 0.0957 | 0.0944 | extremes pulled in, C 1.0, gamma scale |
| thinned | support vector machine | 11 | 0.1010 | 0.1008 | extremes pulled in, C 1.0, gamma scale |
| copies | logistic regression | 11 | 0.1125 | 0.1095 | log scale for long tails, robust scaling, C 0.03 |
| blends | logistic regression | 11 | 0.1132 | 0.1098 | log scale for long tails, robust scaling, C 0.03 |
| thinned | logistic regression | 11 | 0.1147 | 0.1104 | robust scaling, C 0.3 |
| usual | logistic regression | 11 | 0.1127 | 0.1107 | with ratios, log scale for long tails, robust scaling, C 3.0 |
| weights | logistic regression | 11 | 0.1134 | 0.1113 | robust scaling, C 0.3 |
| weights | support vector machine | 11 | 0.1168 | 0.1147 | with ratios, extremes pulled in, robust scaling, C 1.0, gamma scale |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

### Approaches compared

The best model of each approach, scored on the same unseen people:

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| usual (learn from the people as they are) | gradient boosting | 0.082 | 0.924 | 0.866 | 0.818 | 0.610 | 0.716 | 0.830 | 0.188 | 0.921 |
| weights (mistakes on the smaller group count more) | gradient boosting | 0.084 | 0.911 | 0.857 | 0.794 | 0.578 | 0.691 | 0.810 | 0.188 | 0.915 |
| copies (people from the smaller group are repeated) | gradient boosting | 0.081 | 0.930 | 0.893 | 0.821 | 0.621 | 0.733 | 0.839 | 0.199 | 0.906 |
| blends (new people are made up between similar ones (smote)) | gradient boosting | 0.080 | 0.935 | 0.893 | 0.815 | 0.614 | 0.727 | 0.834 | 0.204 | 0.967 |
| thinned (people from the larger group are left out) | gradient boosting | 0.092 | 0.922 | 0.857 | 0.815 | 0.604 | 0.709 | 0.825 | 0.182 | 0.865 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick blends.
- **Sensitivity (recall)** would pick copies or blends.
- **Specificity** would pick copies.
- **ROC AUC** would pick blends.
- **Net benefit** would pick blends.
- **Calibration slope** would pick blends.
- **Expected / observed** would pick thinned.
- **PR AUC** would pick blends.
- **Precision (PPV)** would pick copies.
- **NPV** would pick copies.
- **Log loss** would pick blends.
- **F2** would pick copies.
- **F1** would pick copies.
- **MCC** would pick copies.
- **Balanced accuracy** would pick copies.
- **Accuracy** would pick copies.

Ratios that were tried:

| Input | Why |
|---|---|
| pulse_pressure | Upper minus lower blood pressure |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: the Brier score improved by +0.0006 (95% interval -0.0019 to +0.0033) and ROC AUC changed by -0.003, so the simple model with standard settings is used.

People with a predicted probability of 10% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.085 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.857 | 0.788 to 0.917 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.827 | 0.785 to 0.863 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.924 | 0.895 to 0.952 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.198 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.900 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.987 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.843 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.619 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.946 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.285 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.796 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.719 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.622 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.842 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.834 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 96 | 16 |
| Healthy | 59 | 281 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.924 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.857 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.827 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.546 | passed |

## 7. Limits

- More than half of the published rows are copies and were left out. Results quoted elsewhere usually include them.
- The data does not say how the risk was decided. It may largely follow from blood pressure and blood sugar.

## 8. Rebuild

```bash
cd ml && dvc repro report@maternal-risk
```
