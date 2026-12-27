# Polycystic ovaries: model report

Looks for signs of polycystic ovary syndrome before an ultrasound is made.

Version `4870488902`, logistic regression, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Polycystic ovary syndrome (Kottarathil 2020)](https://www.kaggle.com/api/v1/datasets/download/prasoonkottarathil/polycystic-ovary-syndrome-pcos) |
| Who | 540 women who were seen at ten hospitals in Kerala, India |
| Size | 540 rows |
| With the condition | 33% of rows |
| Fingerprint | `349b0f7964e82ff2` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 10 of 10 inputs differ between the groups. The clearest is Dark patches of skin.
- Long tails, where a log scale may help: Anti-Müllerian hormone (AMH).
- Many extreme values: Days a period lasts (3%). Sick people do have extreme values, so none are removed.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Dark patches of skin | 0.47 | < 0.001 |  |  | 0% |  | chi-squared |
| More hair on the face or body | 0.46 | < 0.001 |  |  | 0% |  | chi-squared |
| Gaining weight | 0.44 | < 0.001 |  |  | 0% |  | chi-squared |
| Periods | 0.40 | < 0.001 |  |  | 0% |  | chi-squared |
| Anti-Müllerian hormone (AMH) | 0.29 | < 0.001 | 5.9 | 3.19 | 0% | 3.29 | Mann-Whitney U |
| Days a period lasts | 0.28 | < 0.001 | 5 | 5 | 0% | 0.83 | Mann-Whitney U |
| Acne | 0.28 | < 0.001 |  |  | 0% |  | chi-squared |
| Body mass index | 0.24 | < 0.001 | 25.1 | 23.6 | 0% | 0.27 | Mann-Whitney U |
| Age | 0.23 | < 0.001 | 29 | 32 | 0% | 0.35 | Mann-Whitney U |
| Losing hair on the head | 0.17 | < 0.001 |  |  | 0% |  | chi-squared |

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
| Two public ultrasound sets repeat a handful of scans thousands of times, some of them in both groups. | Left both out and used the values of 541 real patients. | A check without pictures, and with an honest test. |
| The number of follicles on ultrasound separates the groups best, but it is part of the diagnosis itself. | Left it out. | The check answers a useful question, whether an ultrasound is worth making. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- 1 inputs have long tails, so a log scale is tried.
- 1 inputs have many extreme values, so pulling them in and robust scaling are tried.
- The smaller group is 33% of people, so 4 ways of evening out the groups compete with the usual approach. Each gets the same algorithms and settings.
- 177 people in the smaller group: every algorithm, 16 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| usual | support vector machine | 17 | 0.1191 | 0.1162 | log scale for long tails, extremes pulled in, C 0.3, gamma 0.03 |
| usual | logistic regression | 17 | 0.1166 | 0.1166 | standard |
| thinned | support vector machine | 17 | 0.1229 | 0.1166 | extremes pulled in, C 0.3, gamma 0.01 |
| weights | logistic regression | 17 | 0.1169 | 0.1169 | C 0.3 |
| copies | support vector machine | 17 | 0.1231 | 0.1170 | extremes pulled in, C 0.3, gamma 0.01 |
| blends | support vector machine | 17 | 0.1252 | 0.1171 | extremes pulled in, C 0.3, gamma 0.01 |
| thinned | logistic regression | 17 | 0.1173 | 0.1173 | C 0.3 |
| blends | logistic regression | 17 | 0.1186 | 0.1177 | robust scaling, C 10.0 |
| copies | logistic regression | 17 | 0.1182 | 0.1181 | C 0.1 |
| usual | extra trees | 17 | 0.1222 | 0.1202 | log scale for long tails, extremes pulled in, min_samples_leaf 2, max_features sqrt |
| usual | random forest | 17 | 0.1224 | 0.1210 | extremes pulled in, min_samples_leaf 2, max_features sqrt |
| weights | extra trees | 17 | 0.1221 | 0.1218 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features sqrt |
| thinned | extra trees | 17 | 0.1232 | 0.1221 | extremes pulled in, min_samples_leaf 2, max_features sqrt |
| thinned | random forest | 17 | 0.1245 | 0.1222 | extremes pulled in, min_samples_leaf 2, max_features sqrt |
| copies | extra trees | 17 | 0.1224 | 0.1224 | standard |
| usual | gradient boosting | 17 | 0.1279 | 0.1224 | max_iter 40, learning_rate 0.1, max_leaf_nodes 8, min_samples_leaf 40, l2_regularization 1.0 |
| copies | random forest | 17 | 0.1232 | 0.1232 | standard |
| weights | gradient boosting | 17 | 0.1279 | 0.1233 | max_iter 40, learning_rate 0.1, max_leaf_nodes 8, min_samples_leaf 40, l2_regularization 1.0 |
| blends | extra trees | 17 | 0.1246 | 0.1238 | log scale for long tails, extremes pulled in, min_samples_leaf 5, max_features sqrt |
| weights | support vector machine | 17 | 0.1340 | 0.1247 | extremes pulled in, C 0.1, gamma 0.01 |
| copies | gradient boosting | 17 | 0.1282 | 0.1248 | log scale for long tails, max_iter 80, learning_rate 0.06, max_leaf_nodes 16, min_samples_leaf 20, l2_regularization 10.0 |
| weights | random forest | 17 | 0.1249 | 0.1249 | standard |
| thinned | gradient boosting | 17 | 0.1302 | 0.1249 | log scale for long tails, max_iter 40, learning_rate 0.1, max_leaf_nodes 8, min_samples_leaf 10, l2_regularization 1.0 |
| blends | gradient boosting | 17 | 0.1283 | 0.1250 | log scale for long tails, max_iter 80, learning_rate 0.06, max_leaf_nodes 16, min_samples_leaf 20, l2_regularization 10.0 |
| blends | random forest | 17 | 0.1274 | 0.1271 | log scale for long tails, extremes pulled in, min_samples_leaf 2, max_features sqrt |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

### Approaches compared

The best model of each approach, scored on the same unseen people:

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| usual (learn from the people as they are) | support vector machine | 0.121 | 0.878 | 0.898 | 0.609 | 0.528 | 0.665 | 0.704 | 0.251 | 0.974 |
| weights (mistakes on the smaller group count more) | logistic regression | 0.123 | 0.878 | 0.904 | 0.617 | 0.535 | 0.672 | 0.711 | 0.255 | 0.976 |
| copies (people from the smaller group are repeated) | support vector machine | 0.119 | 0.882 | 0.893 | 0.631 | 0.541 | 0.674 | 0.717 | 0.256 | 0.955 |
| blends (new people are made up between similar ones (smote)) | support vector machine | 0.120 | 0.879 | 0.893 | 0.620 | 0.534 | 0.668 | 0.709 | 0.258 | 0.951 |
| thinned (people from the larger group are left out) | support vector machine | 0.121 | 0.881 | 0.887 | 0.634 | 0.541 | 0.672 | 0.717 | 0.246 | 0.993 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick copies.
- **Sensitivity (recall)** would pick weights.
- **Specificity** would pick thinned.
- **ROC AUC** would pick copies.
- **Net benefit** would pick blends.
- **Calibration slope** would pick thinned.
- **Expected / observed** would pick usual.
- **PR AUC** would pick copies.
- **Precision (PPV)** would pick thinned.
- **NPV** would pick weights.
- **Log loss** would pick copies.
- **F2** would pick weights.
- **F1** would pick copies.
- **MCC** would pick copies.
- **Balanced accuracy** would pick copies.
- **Accuracy** would pick copies or thinned.

**Did it pay off?** On unseen people the playbook's choice made no clear difference: the Brier score improved by -0.0028 (95% interval -0.0074 to +0.0012) and ROC AUC changed by -0.005, so the simple model with standard settings is used.

People with a predicted probability of 14% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.119 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.904 | 0.860 to 0.945 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.620 | 0.571 to 0.670 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.883 | 0.850 to 0.915 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.256 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.960 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 1.002 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.809 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.537 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.930 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.389 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.795 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.674 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.494 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.762 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.713 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 160 | 17 |
| Healthy | 138 | 225 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.883 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.904 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.620 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.462 | passed |

## 7. Limits

- Irregular periods and extra hair are part of how doctors define the condition, so good results are partly built in.
- The women were seen in fertility clinics. Among all women the condition is rarer, and more flags would be wrong.
- It leaves out the number of follicles, which an ultrasound would add.

## 8. Rebuild

```bash
cd ml && dvc repro report@pcos
```
