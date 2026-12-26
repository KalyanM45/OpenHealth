# Baby's heartbeat before birth: model report

Reads the measurements of a heartbeat recording (CTG) of an unborn baby.

Version `4e04c051e8`, gradient boosting, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [UCI Cardiotocography](https://archive.ics.uci.edu/static/public/193/cardiotocography.zip) |
| Who | about 2,100 pieces of heartbeat recordings from Porto, Portugal, judged by three obstetricians |
| Size | 2,113 rows from 352 people |
| With the condition | 22% of rows |
| Fingerprint | `822369c491ee2b92` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 9 of 10 inputs differ between the groups. The clearest is Time with abnormal short-term variability.
- No clear difference on their own: Movements.
- Long tails, where a log scale may help: Time with abnormal long-term variability, Movements, Prolonged decelerations.
- Many extreme values: Time with abnormal long-term variability (8%), Movements (11%), Prolonged decelerations (8%). Sick people do have extreme values, so none are removed.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Time with abnormal short-term variability | 0.77 | < 0.001 | 65 | 41 | 0% | -0.01 | Mann-Whitney U |
| Accelerations | 0.77 | < 0.001 | 0 | 2 | 0% | 1.2 | Mann-Whitney U |
| Time with abnormal long-term variability | 0.73 | < 0.001 | 28.25 | 0 | 0% | 2.21 | Mann-Whitney U |
| Average short-term variability | 0.67 | < 0.001 | 0.45 | 1.275 | 0% | 1.66 | Mann-Whitney U |
| Contractions | 0.48 | < 0.001 | 0.125 | 2.425 | 0% | 0.15 | Mann-Whitney U |
| Baseline heart rate | 0.39 | < 0.001 | 140 | 131 | 0% | 0.02 | Mann-Whitney U |
| Average long-term variability | 0.30 | < 0.001 | 6.925 | 8.85 | 0% | 1.34 | Mann-Whitney U |
| Light decelerations | 0.12 | 0.043 | 0 | 0 | 0% | 1.71 | Mann-Whitney U |
| Movements | 0.10 | 0.117 | 0.975 | 0 | 0% | 7.79 | Mann-Whitney U |
| Prolonged decelerations | 0.10 | < 0.001 | 0 | 0 | 0% | 4.27 | Mann-Whitney U |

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
| One recording was cut into several pieces, which look alike. | Kept all pieces of a recording in one fold. | The score is for recordings the model has never seen. |
| Ten of the values describe a histogram that only one program draws. | Left them out, and turned counts into a rate per ten minutes. | A form with values that a CTG report shows. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 3 inputs have long tails, so a log scale is tried.
- 3 inputs have many extreme values, so pulling them in and robust scaling are tried.
- The smaller group is 30% of people, so 4 ways of evening out the groups compete with the usual approach. Each gets the same algorithms and settings.
- 104 people in the smaller group: every algorithm, 10 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| usual | random forest | 11 | 0.0638 | 0.0620 | min_samples_leaf 2, max_features sqrt |
| copies | gradient boosting | 11 | 0.0640 | 0.0622 | max_iter 160, learning_rate 0.06, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 10.0 |
| usual | gradient boosting | 11 | 0.0633 | 0.0633 | standard |
| usual | extra trees | 11 | 0.0709 | 0.0637 | extremes pulled in, min_samples_leaf 2, max_features 1.0 |
| weights | gradient boosting | 11 | 0.0642 | 0.0638 | max_iter 160, learning_rate 0.06, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 10.0 |
| blends | gradient boosting | 11 | 0.0664 | 0.0660 | max_iter 160, learning_rate 0.06, max_leaf_nodes 16, min_samples_leaf 40, l2_regularization 10.0 |
| thinned | random forest | 11 | 0.0712 | 0.0687 | min_samples_leaf 2, max_features sqrt |
| thinned | gradient boosting | 11 | 0.0690 | 0.0690 | standard |
| blends | random forest | 11 | 0.0717 | 0.0695 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| copies | random forest | 11 | 0.0702 | 0.0698 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| thinned | extra trees | 11 | 0.0805 | 0.0704 | extremes pulled in, min_samples_leaf 2, max_features 1.0 |
| thinned | support vector machine | 11 | 0.0750 | 0.0705 | with ratios, log scale for long tails, robust scaling, C 10.0, gamma 0.01 |
| usual | support vector machine | 11 | 0.0734 | 0.0708 | with ratios, log scale for long tails, robust scaling, C 10.0, gamma 0.01 |
| copies | support vector machine | 11 | 0.0750 | 0.0710 | with ratios, log scale for long tails, robust scaling, C 10.0, gamma 0.01 |
| weights | random forest | 11 | 0.0734 | 0.0715 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| weights | extra trees | 11 | 0.0782 | 0.0716 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| copies | extra trees | 11 | 0.0752 | 0.0716 | log scale for long tails, extremes pulled in, min_samples_leaf 10, max_features 0.5 |
| blends | support vector machine | 11 | 0.0766 | 0.0718 | with ratios, log scale for long tails, robust scaling, C 10.0, gamma 0.01 |
| blends | extra trees | 11 | 0.0767 | 0.0721 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features 0.5 |
| thinned | logistic regression | 11 | 0.0745 | 0.0745 | standard |
| copies | logistic regression | 11 | 0.0759 | 0.0752 | robust scaling, C 0.3 |
| weights | logistic regression | 11 | 0.0754 | 0.0754 | standard |
| blends | logistic regression | 11 | 0.0761 | 0.0754 | robust scaling, C 0.3 |
| usual | logistic regression | 11 | 0.0759 | 0.0759 | standard |
| weights | support vector machine | 11 | 0.0951 | 0.0855 | with ratios, log scale for long tails, robust scaling, C 10.0, gamma 0.01 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

### Approaches compared

The best model of each approach, scored on the same unseen people:

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| usual (learn from the people as they are) | random forest | 0.067 | 0.955 | 0.906 | 0.846 | 0.626 | 0.740 | 0.859 | 0.164 | 1.083 |
| weights (mistakes on the smaller group count more) | gradient boosting | 0.079 | 0.943 | 0.912 | 0.841 | 0.619 | 0.738 | 0.857 | 0.180 | 0.911 |
| copies (people from the smaller group are repeated) | gradient boosting | 0.081 | 0.939 | 0.891 | 0.854 | 0.634 | 0.741 | 0.862 | 0.172 | 0.794 |
| blends (new people are made up between similar ones (smote)) | gradient boosting | 0.081 | 0.937 | 0.889 | 0.852 | 0.631 | 0.738 | 0.860 | 0.170 | 0.793 |
| thinned (people from the larger group are left out) | random forest | 0.084 | 0.936 | 0.884 | 0.863 | 0.647 | 0.748 | 0.868 | 0.169 | 0.918 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick usual.
- **Sensitivity (recall)** would pick weights.
- **Specificity** would pick thinned.
- **ROC AUC** would pick usual.
- **Net benefit** would pick weights.
- **Calibration slope** would pick thinned.
- **Expected / observed** would pick copies.
- **PR AUC** would pick usual.
- **Precision (PPV)** would pick thinned.
- **NPV** would pick weights.
- **Log loss** would pick usual.
- **F2** would pick weights.
- **F1** would pick thinned.
- **MCC** would pick thinned.
- **Balanced accuracy** would pick weights.
- **Accuracy** would pick thinned.

Ratios that were tried:

| Input | Why |
|---|---|
| stillness | Time with too little variability of either kind |

**Did it pay off?** On unseen people the playbook's choice made no clear difference: the Brier score improved by +0.0005 (95% interval -0.0032 to +0.0041) and ROC AUC changed by +0.000, so the simple model with standard settings is used.

People with a predicted probability of 19% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation, each person kept in a single fold.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.066 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.914 | 0.874 to 0.951 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.848 | 0.801 to 0.890 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.956 | 0.937 to 0.972 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.174 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 1.186 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.047 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.882 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.630 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.972 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.219 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.839 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.746 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.677 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.881 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.862 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 427 | 40 |
| Healthy | 251 | 1395 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.956 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.914 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.848 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.614 | passed |

## 7. Limits

- It repeats the judgement of three doctors about the recording. It does not know how the babies were after birth.
- The measurements come from one program, SisPorto. Other machines may measure differently.

## 8. Rebuild

```bash
cd ml && dvc repro report@fetal-health
```
