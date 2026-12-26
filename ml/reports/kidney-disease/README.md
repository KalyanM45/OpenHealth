# Chronic kidney disease: model report

Looks for signs of long-term kidney disease in blood and urine tests.

Version `37b88f8e72`, gradient boosting, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI Chronic Kidney Disease](https://archive.ics.uci.edu/static/public/336/data.csv) |
| Who | 400 people at one hospital in Tamil Nadu, India, 250 of them with chronic kidney disease |
| Size | 400 rows |
| With the condition | 62% of rows |
| Fingerprint | `825530e3cb7eb0cd` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 16 of 17 inputs differ between the groups. The clearest is Haemoglobin.
- No clear difference on their own: Potassium.
- Often missing: Haemoglobin (13%), Specific gravity (12%), Albumin (12%), Sodium (22%), Blood sugar, at any time (11%), Sugar (12%), White blood cells (26%), Potassium (22%).
- Missing much more often in one group, so a gap itself hints at the answer: Haemoglobin, Specific gravity, Albumin, Sodium, Blood sugar, at any time, Sugar, White blood cells, Potassium.
- Long tails, where a log scale may help: Creatinine, Urea, Blood sugar, at any time.
- Many extreme values: Creatinine (7%), Urea (3%), Blood sugar, at any time (4%). Sick people do have extreme values, so none are removed.
- Only 150 people in the smaller group for 17 inputs: a complex model would overfit easily.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Haemoglobin | 0.94 | < 0.001 | 10.9 | 15 | 13% | -0.34 | Mann-Whitney U |
| Creatinine | 0.84 | < 0.001 | 2.25 | 0.9 | 4% | 7.51 | Mann-Whitney U |
| Specific gravity | 0.84 | < 0.001 | 1.015 | 1.02 | 12% | -0.17 | Mann-Whitney U |
| Albumin | 0.73 | < 0.001 |  |  | 12% |  | chi-squared |
| Sodium | 0.60 | < 0.001 | 136 | 141 | 22% | -0.98 | Mann-Whitney U |
| High blood pressure | 0.58 | < 0.001 |  |  | 0% |  | chi-squared |
| Diabetes | 0.55 | < 0.001 |  |  | 0% |  | chi-squared |
| Urea | 0.50 | < 0.001 | 53 | 33 | 5% | 2.63 | Mann-Whitney U |
| Blood sugar, at any time | 0.49 | < 0.001 | 143.5 | 107.5 | 11% | 2.01 | Mann-Whitney U |
| Poor appetite | 0.39 | < 0.001 |  |  | 0% |  | chi-squared |
| Sugar | 0.39 | < 0.001 |  |  | 12% |  | chi-squared |
| Swollen feet or ankles | 0.37 | < 0.001 |  |  | 0% |  | chi-squared |
| Age | 0.33 | < 0.001 | 59 | 46 | 2% | -0.67 | Mann-Whitney U |
| Diastolic blood pressure | 0.33 | < 0.001 | 80 | 70 | 3% | 1.61 | Mann-Whitney U |
| White blood cells | 0.23 | < 0.001 | 8800 | 7500 | 26% | 1.62 | Mann-Whitney U |
| Coronary heart disease | 0.23 | < 0.001 |  |  | 0% |  | chi-squared |
| Potassium | 0.01 | 0.931 | 4.3 | 4.5 | 22% | 0.46 | Mann-Whitney U |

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
| Tests are missing far more often for the ill. Which values are missing separates the groups with a ROC AUC of 0.85. | Left out the four tests with the most gaps or that repeat another one, and fill gaps without telling the model. | Part of the near-perfect score may still come from this, and the limits say so. |
| A sodium of 4.5 and potassium of 39 and 47, which nobody survives. | Treated them as missing. | The rest of those people's values are still used. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 4 inputs have long tails, so a log scale is tried.
- 4 inputs have many extreme values, so pulling them in and robust scaling are tried.
- 8 inputs are often missing, so marking the gaps is tried as well as filling them.
- The smaller group is 38% of people, so 4 ways of evening out the groups compete with the usual approach. Each gets the same algorithms and settings.
- 150 people in the smaller group: every algorithm, 16 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| blends | gradient boosting | 17 | 0.0073 | 0.0034 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| copies | gradient boosting | 17 | 0.0069 | 0.0040 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| weights | gradient boosting | 17 | 0.0057 | 0.0040 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| usual | gradient boosting | 17 | 0.0062 | 0.0040 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| usual | support vector machine | 17 | 0.0065 | 0.0050 | with ratios, log scale for long tails, C 1.0, gamma scale |
| weights | support vector machine | 17 | 0.0065 | 0.0052 | with ratios, log scale for long tails, extremes pulled in, C 0.3, gamma scale |
| weights | extra trees | 17 | 0.0169 | 0.0052 | log scale for long tails, extremes pulled in, min_samples_leaf 2, max_features 0.5 |
| copies | support vector machine | 17 | 0.0074 | 0.0053 | with ratios, log scale for long tails, extremes pulled in, C 0.3, gamma scale |
| thinned | support vector machine | 17 | 0.0073 | 0.0053 | with ratios, log scale for long tails, C 1.0, gamma scale |
| blends | support vector machine | 17 | 0.0066 | 0.0055 | with ratios, log scale for long tails, C 1.0, gamma scale |
| copies | extra trees | 17 | 0.0165 | 0.0055 | extremes pulled in, min_samples_leaf 2, max_features 0.5 |
| blends | extra trees | 17 | 0.0166 | 0.0056 | with ratios, min_samples_leaf 2, max_features 0.5 |
| thinned | extra trees | 17 | 0.0207 | 0.0062 | extremes pulled in, min_samples_leaf 2, max_features 0.5 |
| usual | extra trees | 17 | 0.0207 | 0.0063 | with ratios, min_samples_leaf 2, max_features 0.5 |
| thinned | gradient boosting | 17 | 0.0093 | 0.0066 | with ratios, gaps marked, max_iter 160, learning_rate 0.1, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 0.0 |
| weights | logistic regression | 17 | 0.0104 | 0.0070 | with ratios, log scale for long tails, C 3.0 |
| usual | logistic regression | 17 | 0.0108 | 0.0071 | with ratios, log scale for long tails, C 3.0 |
| blends | logistic regression | 17 | 0.0100 | 0.0072 | with ratios, log scale for long tails, C 3.0 |
| copies | logistic regression | 17 | 0.0101 | 0.0074 | with ratios, log scale for long tails, C 3.0 |
| thinned | logistic regression | 17 | 0.0123 | 0.0074 | with ratios, log scale for long tails, robust scaling, C 10.0 |
| usual | random forest | 17 | 0.0151 | 0.0125 | min_samples_leaf 2, max_features 0.5 |
| copies | random forest | 17 | 0.0147 | 0.0128 | min_samples_leaf 2, max_features 0.5 |
| blends | random forest | 17 | 0.0165 | 0.0134 | log scale for long tails, extremes pulled in, min_samples_leaf 2, max_features 0.5 |
| weights | random forest | 17 | 0.0152 | 0.0137 | min_samples_leaf 2, max_features 0.5 |
| thinned | random forest | 17 | 0.0189 | 0.0150 | min_samples_leaf 2, max_features 0.5 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

### Approaches compared

The best model of each approach, scored on the same unseen people:

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| usual (learn from the people as they are) | gradient boosting | 0.007 | 1.000 | 0.984 | 1.000 | 1.000 | 0.992 | 0.990 | 0.615 | 1.443 |
| weights (mistakes on the smaller group count more) | gradient boosting | 0.006 | 1.000 | 0.992 | 0.993 | 0.996 | 0.994 | 0.993 | 0.618 | 1.872 |
| copies (people from the smaller group are repeated) | gradient boosting | 0.009 | 0.999 | 0.988 | 0.993 | 0.996 | 0.992 | 0.990 | 0.615 | 1.172 |
| blends (new people are made up between similar ones (smote)) | gradient boosting | 0.006 | 1.000 | 0.996 | 1.000 | 1.000 | 0.998 | 0.998 | 0.623 | 1.887 |
| thinned (people from the larger group are left out) | support vector machine | 0.007 | 1.000 | 0.988 | 1.000 | 1.000 | 0.994 | 0.993 | 0.618 | 3.196 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick blends.
- **Sensitivity (recall)** would pick blends.
- **ROC AUC** would pick thinned.
- **Net benefit** would pick blends.
- **Calibration slope** would pick copies.
- **Expected / observed** would pick thinned.
- **PR AUC** would pick weights or thinned.
- **NPV** would pick blends.
- **Log loss** would pick weights.
- **F2** would pick blends.
- **F1** would pick blends.
- **MCC** would pick blends.
- **Balanced accuracy** would pick blends.
- **Accuracy** would pick blends.

Ratios that were tried:

| Input | Why |
|---|---|
| urea_creatinine | Urea against creatinine, which helps tell kidney disease from dehydration |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: the Brier score improved by -0.0025 (95% interval -0.0074 to +0.0012) and ROC AUC changed by +0.000, so the simple model with standard settings is used.

People with a predicted probability of 50% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.005 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.992 | 0.980 to 1.000 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.993 | 0.976 to 1.000 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 1.000 | 0.999 to 1.000 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.618 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.874 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.997 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 1.000 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.996 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.987 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.025 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.993 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.994 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.984 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.993 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.993 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 248 | 2 |
| Healthy | 1 | 149 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 1.000 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.992 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.993 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.978 | passed |

## 7. Limits

- Most patients had advanced disease and the others were healthy, so it looks better here than it would for early disease.
- Tests are missing much more often for the ill, so part of the result may come from who was tested for what.

## 8. Rebuild

```bash
cd ml && dvc repro report@kidney-disease
```
