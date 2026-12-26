# Appendicitis in children: model report

Looks for signs of appendicitis in a child with tummy pain, before an ultrasound.

Version `d0c867c387`, random forest, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Regensburg Pediatric Appendicitis (Marcinkevics et al. 2023)](https://archive.ics.uci.edu/static/public/938/data.csv) |
| Who | 780 children with suspected appendicitis at one hospital in Regensburg, Germany |
| Size | 780 rows |
| With the condition | 59% of rows |
| Fingerprint | `5e5a614c9576df8c` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 15 of 15 inputs differ between the groups. The clearest is CRP.
- Often missing: Neutrophils (13%), Ketones in the urine (25%).
- Missing much more often in one group, so a gap itself hints at the answer: Ketones in the urine.
- Long tails, where a log scale may help: CRP.
- Many extreme values: CRP (8%). Sick people do have extreme values, so none are removed.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| CRP | 0.46 | < 0.001 | 16 | 1 | 1% | 2.93 | Mann-Whitney U |
| White blood cells | 0.45 | < 0.001 | 14.3 | 9 | 1% | 0.76 | Mann-Whitney U |
| Neutrophils | 0.41 | < 0.001 | 79.2 | 66.95 | 13% | -0.66 | Mann-Whitney U |
| Tense belly wall | 0.37 | < 0.001 |  |  | 1% |  | chi-squared |
| Temperature | 0.21 | < 0.001 | 37.4 | 37 | 1% | 0.7 | Mann-Whitney U |
| Ketones in the urine | 0.20 | < 0.001 |  |  | 25% |  | chi-squared |
| Right side hurts when the left is let go | 0.18 | < 0.001 |  |  | 2% |  | chi-squared |
| Feels or is sick | 0.17 | < 0.001 |  |  | 1% |  | chi-squared |
| No appetite | 0.16 | < 0.001 |  |  | 1% |  | chi-squared |
| Sex | 0.12 | 0.002 |  |  | 0% |  | chi-squared |
| Pain low on the right | 0.10 | 0.006 |  |  | 1% |  | chi-squared |
| Age | 0.10 | 0.017 | 11.36 | 11.9 | 0% | -0.44 | Mann-Whitney U |
| Pain moved there from elsewhere | 0.09 | 0.012 |  |  | 1% |  | chi-squared |
| Coughing hurts | 0.09 | 0.014 |  |  | 2% |  | chi-squared |
| Stretching the right leg back hurts | 0.07 | 0.045 |  |  | 4% |  | chi-squared |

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
| Children who were not operated on were diagnosed partly by the width of the appendix on ultrasound. | Left out everything from the ultrasound, although it lifts the ROC AUC from 0.80 to 0.92. | The model answers a harder question that comes earlier, before the ultrasound. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 inputs have long tails, so a log scale is tried.
- 1 inputs have many extreme values, so pulling them in and robust scaling are tried.
- 2 inputs are often missing, so marking the gaps is tried as well as filling them.
- 317 people in the smaller group: every algorithm, 16 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| usual | support vector machine | 17 | 0.1805 | 0.1721 | log scale for long tails, robust scaling, gaps marked, C 3.0, gamma 0.03 |
| usual | gradient boosting | 17 | 0.1775 | 0.1723 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| usual | logistic regression | 17 | 0.1791 | 0.1731 | with ratios, log scale for long tails, extremes pulled in, robust scaling, gaps marked, C 0.3 |
| usual | random forest | 17 | 0.1746 | 0.1746 | standard |
| usual | extra trees | 17 | 0.1806 | 0.1746 | log scale for long tails, extremes pulled in, min_samples_leaf 2, max_features 0.5 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

Ratios that were tried:

| Input | Why |
|---|---|
| neutrophils | The number of neutrophils, from their share of the white blood cells |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: the Brier score improved by -0.0001 (95% interval -0.0059 to +0.0060) and ROC AUC changed by -0.002, so the simple model with standard settings is used.

People with a predicted probability of 38% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.175 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.892 | 0.864 to 0.921 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.435 | 0.379 to 0.491 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.811 | 0.783 to 0.841 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.387 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.221 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.996 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.874 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.698 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.734 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.520 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.845 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.783 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.376 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.664 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.706 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 413 | 50 |
| Healthy | 179 | 138 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 376 | 0.796 | 0.830 | 0.511 |
| Male | 403 | 0.815 | 0.939 | 0.340 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.811 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.892 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.435 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.275 | passed |

## 7. Limits

- Children who were not operated on were diagnosed by a score that uses some of the same signs.
- All of them were already in hospital with tummy pain. It is not meant for children without pain, or for adults.
- In testing it caught 83% of women and 94% of men who had the condition.

## 8. Rebuild

```bash
cd ml && dvc repro report@appendicitis
```
