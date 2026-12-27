# Sepsis in intensive care: model report

Looks for the first signs of sepsis in the latest measurements of someone in intensive care.

Version `d712633cff`, gradient boosting, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [PhysioNet Challenge 2019 (Reyna et al.)](https://www.kaggle.com/api/v1/datasets/download/salikhussaini49/prediction-of-sepsis) |
| Who | 10,257 people in intensive care at two US hospitals, chosen at random from 40,336 |
| Size | 10,257 rows |
| With the condition | 7% of rows |
| Fingerprint | `faa9a32cbcf666c9` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 10 of 13 inputs differ between the groups. The clearest is Urea nitrogen.
- No clear difference on their own: Platelets, Oxygen level, Sex.
- Often missing: Urea nitrogen (15%), White blood cells (18%), Creatinine (16%), Blood sugar (11%), Platelets (18%).
- Long tails, where a log scale may help: Urea nitrogen, White blood cells, Creatinine, Blood sugar, Platelets, Oxygen level.
- Many extreme values: Urea nitrogen (3%), Creatinine (8%). Sick people do have extreme values, so none are removed.
- The groups are very uneven, so accuracy alone would look good even for a useless model.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Urea nitrogen | 0.22 | < 0.001 | 21 | 16 | 15% | 2.82 | Mann-Whitney U |
| Temperature | 0.20 | < 0.001 | 37.11 | 36.8 | 3% | -0.12 | Mann-Whitney U |
| Heart rate | 0.18 | < 0.001 | 88 | 82 | 0% | 0.49 | Mann-Whitney U |
| White blood cells | 0.17 | < 0.001 | 11.4 | 10 | 18% | 15.43 | Mann-Whitney U |
| Breaths | 0.14 | < 0.001 | 19 | 18 | 1% | 1.59 | Mann-Whitney U |
| Mean blood pressure | 0.08 | < 0.001 | 79 | 81 | 0% | 0.88 | Mann-Whitney U |
| Creatinine | 0.07 | 0.004 | 1 | 0.9 | 16% | 5.3 | Mann-Whitney U |
| Age | 0.06 | 0.013 | 65 | 63.37 | 0% | -0.45 | Mann-Whitney U |
| Blood sugar | 0.06 | 0.029 | 125 | 121 | 11% | 2.45 | Mann-Whitney U |
| Upper blood pressure | 0.05 | 0.037 | 120 | 122 | 1% | 0.44 | Mann-Whitney U |
| Platelets | 0.04 | 0.152 | 184 | 189 | 18% | 2.58 | Mann-Whitney U |
| Oxygen level | 0.02 | 0.410 | 97 | 97.5 | 0% | -7.57 | Mann-Whitney U |
| Sex | 0.01 | 0.410 |  |  | 0% |  | chi-squared |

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
| People who get sepsis are watched for longer, so the time in intensive care would give the answer away. | Took one moment per person, drawn from the same hours for both groups, and left the time out. | The model has to judge by the measurements. |
| Lactate, which doctors look at first, is missing for most people. | Left it out, because the form asks for every value and gaps would say who was suspected already. | A weaker but fairer model. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 6 inputs have long tails, so a log scale is tried.
- 2 inputs have many extreme values, so pulling them in and robust scaling are tried.
- 5 inputs are often missing, so marking the gaps is tried as well as filling them.
- The smaller group is 7% of people, so 4 ways of evening out the groups compete with the usual approach. Each gets the same algorithms and settings.
- 10,257 rows are too many for a support vector machine to be tried in reasonable time.
- 703 people in the smaller group: 4 algorithms, 16 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| usual | gradient boosting | 17 | 0.0608 | 0.0598 | with ratios, gaps marked, max_iter 160, learning_rate 0.06, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 1.0 |
| usual | random forest | 17 | 0.0608 | 0.0599 | with ratios, gaps marked, min_samples_leaf 20, max_features 0.5 |
| weights | gradient boosting | 17 | 0.0610 | 0.0601 | with ratios, extremes pulled in, gaps marked, max_iter 80, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 0.0 |
| usual | extra trees | 17 | 0.0616 | 0.0602 | with ratios, gaps marked, min_samples_leaf 2, max_features 0.5 |
| copies | gradient boosting | 17 | 0.0611 | 0.0602 | with ratios, gaps marked, max_iter 160, learning_rate 0.06, max_leaf_nodes 4, min_samples_leaf 20, l2_regularization 1.0 |
| usual | logistic regression | 17 | 0.0624 | 0.0607 | log scale for long tails, extremes pulled in, gaps marked, C 0.1 |
| thinned | gradient boosting | 17 | 0.0616 | 0.0607 | with ratios, log scale for long tails, gaps marked, max_iter 40, learning_rate 0.06, max_leaf_nodes 8, min_samples_leaf 10, l2_regularization 0.0 |
| copies | logistic regression | 17 | 0.0627 | 0.0607 | log scale for long tails, extremes pulled in, gaps marked, C 0.03 |
| blends | logistic regression | 17 | 0.0627 | 0.0608 | log scale for long tails, extremes pulled in, gaps marked, C 0.03 |
| weights | logistic regression | 17 | 0.0628 | 0.0608 | log scale for long tails, extremes pulled in, gaps marked, C 0.03 |
| thinned | logistic regression | 17 | 0.0634 | 0.0609 | with ratios, log scale for long tails, extremes pulled in, robust scaling, gaps marked, C 0.3 |
| thinned | extra trees | 17 | 0.0620 | 0.0610 | log scale for long tails, gaps marked, min_samples_leaf 2, max_features 0.5 |
| thinned | random forest | 17 | 0.0612 | 0.0610 | with ratios, gaps marked, min_samples_leaf 20, max_features 0.5 |
| weights | extra trees | 17 | 0.0633 | 0.0613 | with ratios, gaps marked, min_samples_leaf 20, max_features 0.5 |
| copies | extra trees | 17 | 0.0643 | 0.0620 | with ratios, gaps marked, min_samples_leaf 20, max_features 0.5 |
| weights | random forest | 17 | 0.0655 | 0.0627 | with ratios, gaps marked, min_samples_leaf 20, max_features 0.5 |
| copies | random forest | 17 | 0.0653 | 0.0627 | with ratios, gaps marked, min_samples_leaf 20, max_features 0.5 |
| blends | extra trees | 17 | 0.0639 | 0.0631 | with ratios, log scale for long tails, min_samples_leaf 20, max_features sqrt |
| blends | gradient boosting | 17 | 0.0646 | 0.0635 | log scale for long tails, extremes pulled in, max_iter 40, learning_rate 0.1, max_leaf_nodes 4, min_samples_leaf 40, l2_regularization 0.0 |
| blends | random forest | 17 | 0.0649 | 0.0639 | with ratios, log scale for long tails, min_samples_leaf 20, max_features sqrt |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

### Approaches compared

The best model of each approach, scored on the same unseen people:

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| usual (learn from the people as they are) | gradient boosting | 0.060 | 0.740 | 0.903 | 0.350 | 0.093 | 0.168 | 0.388 | 0.041 | 0.996 |
| weights (mistakes on the smaller group count more) | gradient boosting | 0.060 | 0.733 | 0.916 | 0.308 | 0.089 | 0.162 | 0.349 | 0.043 | 1.131 |
| copies (people from the smaller group are repeated) | gradient boosting | 0.060 | 0.722 | 0.907 | 0.295 | 0.086 | 0.158 | 0.337 | 0.042 | 1.076 |
| blends (new people are made up between similar ones (smote)) | logistic regression | 0.061 | 0.696 | 0.903 | 0.246 | 0.081 | 0.149 | 0.291 | 0.040 | 0.872 |
| thinned (people from the larger group are left out) | gradient boosting | 0.061 | 0.718 | 0.919 | 0.296 | 0.088 | 0.160 | 0.339 | 0.039 | 1.077 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick thinned.
- **Specificity** would pick usual.
- **ROC AUC** would pick usual.
- **Net benefit** would pick weights.
- **Calibration slope** would pick usual.
- **Expected / observed** would pick usual.
- **PR AUC** would pick weights.
- **Precision (PPV)** would pick usual.
- **NPV** would pick weights.
- **Log loss** would pick usual.
- **F2** would pick usual.
- **F1** would pick usual.
- **MCC** would pick usual.
- **Balanced accuracy** would pick usual.
- **Accuracy** would pick usual.

Ratios that were tried:

| Input | Why |
|---|---|
| shock_index | Heart rate against blood pressure, which rises as the circulation fails |
| urea_creatinine | Urea against creatinine |

**Did it pay off?** On unseen people the playbook's choice was clearly better: the Brier score improved by +0.0008 (95% interval +0.0003 to +0.0012) and ROC AUC changed by +0.018, so the tuned model is used.

People with a predicted probability of 3% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.060 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.903 | 0.880 to 0.925 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.350 | 0.341 to 0.359 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.740 | 0.721 to 0.758 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.040 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.996 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.000 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.191 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.093 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.980 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.225 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.329 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.168 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.136 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.627 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.388 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 635 | 68 |
| Healthy | 6211 | 3343 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 4470 | 0.727 | 0.902 | 0.336 |
| Male | 5787 | 0.749 | 0.904 | 0.361 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.740 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.903 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.350 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.062 | passed |

## 7. Limits

- It only fits people who are already in intensive care.
- Sepsis is hard to see six hours ahead. Many alarms are false, and it misses some people.

## 8. Rebuild

```bash
cd ml && dvc repro report@sepsis
```
