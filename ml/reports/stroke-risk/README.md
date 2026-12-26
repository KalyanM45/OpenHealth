# Stroke risk: model report

Compares an adult with people who have had a stroke. Age counts most.

Version `21156c1a91`, support vector machine, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Stroke Prediction Dataset](https://huggingface.co/datasets/Nnaodeh/Stroke_Prediction_Dataset/resolve/main/Healthcare-stroke-data.csv) |
| Who | about 4,250 adults, 6% of whom had had a stroke |
| Size | 4,254 rows |
| With the condition | 6% of rows |
| Fingerprint | `658788044d7b4701` |

The pipeline stops if the download changed, a column is missing, a value is outside what the app accepts, a code is unknown, a class is absent, or rows are duplicated.

## 2. What the data shows

- 5 of 7 inputs differ between the groups. The clearest is Age.
- No clear difference on their own: Body mass index, Sex.
- Often missing: Smoking (20%).
- Missing much more often in one group, so a gap itself hints at the answer: Body mass index.
- Many extreme values: Average blood sugar (2%). Sick people do have extreme values, so none are removed.
- The groups are very uneven, so accuracy alone would look good even for a useless model.

![Distribution of every input, by condition](data/distributions.png)

Heights are shares of each group. The first and last bars also hold the most extreme 1% of values.

| Input | Separation | Adjusted p | Median with | Median without | Missing | Skew | Test |
|---|---|---|---|---|---|---|---|
| Age | 0.61 | < 0.001 | 71 | 49 | 0% | 0.02 | Mann-Whitney U |
| Average blood sugar | 0.21 | < 0.001 | 105.92 | 91.95 | 0% | 1.46 | Mann-Whitney U |
| Heart disease | 0.12 | < 0.001 |  |  | 0% |  | chi-squared |
| High blood pressure | 0.12 | < 0.001 |  |  | 0% |  | chi-squared |
| Smoking | 0.05 | 0.010 |  |  | 20% |  | chi-squared |
| Body mass index | 0.03 | 0.502 | 29.65 | 29.2 | 4% | 1.24 | Mann-Whitney U |
| Sex | 0.02 | 0.204 |  |  | 0% |  | chi-squared |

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
| Children are in the data and almost never have a stroke, which makes any model look better. | Kept adults only. | The ROC AUC falls from 0.84 to about 0.81, which is the honest number. |
| Age alone reaches a ROC AUC of 0.80. | Kept the other values, but say on the page that age does nearly all the work. | Nobody should read it as a verdict on their habits. |
| Marriage, kind of work and place of living are in the data. | Left them out. They mostly stand for age, and added nothing in a check. | Fewer personal questions. |

## 4. Model

The [playbook](../playbook/README.md) looked at the data and decided what was worth trying:

- Ratios that doctors use exist for this condition, so they may compete with the plain inputs.
- 1 inputs have many extreme values, so pulling them in and robust scaling are tried.
- 1 inputs are often missing, so marking the gaps is tried as well as filling them.
- The smaller group is 6% of people, so 4 ways of evening out the groups compete with the usual approach. Each gets the same algorithms and settings.
- 247 people in the smaller group: every algorithm, 16 settings each.

| Approach | Algorithm | Versions tried | Brier, standard settings | Brier, best version | Best version |
|---|---|---|---|---|---|
| copies | support vector machine | 17 | 0.0542 | 0.0494 | with ratios, gaps marked, C 0.1, gamma 0.03 |
| usual | extra trees | 17 | 0.0512 | 0.0495 | with ratios, extremes pulled in, gaps marked, min_samples_leaf 10, max_features sqrt |
| usual | gradient boosting | 17 | 0.0509 | 0.0496 | extremes pulled in, gaps marked, max_iter 80, learning_rate 0.03, max_leaf_nodes 8, min_samples_leaf 10, l2_regularization 0.0 |
| usual | random forest | 17 | 0.0513 | 0.0496 | with ratios, extremes pulled in, gaps marked, min_samples_leaf 10, max_features sqrt |
| blends | support vector machine | 17 | 0.0543 | 0.0496 | extremes pulled in, gaps marked, C 0.1, gamma 0.01 |
| usual | logistic regression | 17 | 0.0505 | 0.0498 | extremes pulled in, robust scaling, gaps marked, C 0.3 |
| thinned | extra trees | 17 | 0.0514 | 0.0500 | with ratios, extremes pulled in, gaps marked, min_samples_leaf 2, max_features sqrt |
| copies | logistic regression | 17 | 0.0507 | 0.0501 | extremes pulled in, robust scaling, gaps marked, C 0.3 |
| weights | logistic regression | 17 | 0.0508 | 0.0501 | extremes pulled in, robust scaling, gaps marked, C 0.3 |
| blends | logistic regression | 17 | 0.0510 | 0.0502 | extremes pulled in, robust scaling, gaps marked, C 0.3 |
| weights | extra trees | 17 | 0.0522 | 0.0502 | extremes pulled in, gaps marked, min_samples_leaf 20, max_features 1.0 |
| weights | gradient boosting | 17 | 0.0510 | 0.0502 | extremes pulled in, gaps marked, max_iter 80, learning_rate 0.03, max_leaf_nodes 4, min_samples_leaf 10, l2_regularization 1.0 |
| copies | extra trees | 17 | 0.0526 | 0.0503 | gaps marked, min_samples_leaf 20, max_features sqrt |
| copies | gradient boosting | 17 | 0.0511 | 0.0504 | extremes pulled in, gaps marked, max_iter 80, learning_rate 0.03, max_leaf_nodes 4, min_samples_leaf 10, l2_regularization 1.0 |
| thinned | random forest | 17 | 0.0512 | 0.0504 | with ratios, extremes pulled in, gaps marked, min_samples_leaf 10, max_features sqrt |
| thinned | gradient boosting | 17 | 0.0545 | 0.0505 | extremes pulled in, gaps marked, max_iter 80, learning_rate 0.03, max_leaf_nodes 4, min_samples_leaf 10, l2_regularization 1.0 |
| thinned | logistic regression | 17 | 0.0519 | 0.0506 | extremes pulled in, robust scaling, gaps marked, C 0.3 |
| thinned | support vector machine | 17 | 0.0518 | 0.0506 | extremes pulled in, gaps marked, C 0.1, gamma scale |
| copies | random forest | 17 | 0.0541 | 0.0507 | with ratios, gaps marked, min_samples_leaf 20, max_features sqrt |
| weights | random forest | 17 | 0.0542 | 0.0509 | with ratios, extremes pulled in, gaps marked, min_samples_leaf 20, max_features sqrt |
| blends | extra trees | 17 | 0.0541 | 0.0523 | gaps marked, min_samples_leaf 20, max_features sqrt |
| blends | gradient boosting | 17 | 0.0551 | 0.0525 | with ratios, extremes pulled in, gaps marked, max_iter 40, learning_rate 0.03, max_leaf_nodes 4, min_samples_leaf 10, l2_regularization 0.0 |
| usual | support vector machine | 17 | 0.0549 | 0.0529 | with ratios, gaps marked, C 0.1, gamma scale |
| blends | random forest | 17 | 0.0558 | 0.0542 | gaps marked, min_samples_leaf 20, max_features sqrt |
| weights | support vector machine | 17 | 0.0572 | 0.0567 | extremes pulled in, gaps marked, C 0.1, gamma 0.01 |

Brier score: lower is better. These scores picked the winner, so they are slightly too good.

### Approaches compared

The best model of each approach, scored on the same unseen people:

| Approach | Best model | Brier score | ROC AUC | Sensitivity (recall) | Specificity | Precision (PPV) | F1 | Accuracy | Net benefit | Calibration slope |
|---|---|---|---|---|---|---|---|---|---|---|
| usual (learn from the people as they are) | extra trees | 0.050 | 0.817 | 0.911 | 0.489 | 0.099 | 0.179 | 0.514 | 0.039 | 1.094 |
| weights (mistakes on the smaller group count more) | logistic regression | 0.050 | 0.819 | 0.911 | 0.508 | 0.102 | 0.184 | 0.531 | 0.042 | 0.963 |
| copies (people from the smaller group are repeated) | support vector machine | 0.049 | 0.822 | 0.915 | 0.518 | 0.105 | 0.188 | 0.541 | 0.044 | 0.944 |
| blends (new people are made up between similar ones (smote)) | support vector machine | 0.050 | 0.818 | 0.903 | 0.528 | 0.105 | 0.189 | 0.549 | 0.044 | 0.835 |
| thinned (people from the larger group are left out) | extra trees | 0.051 | 0.812 | 0.907 | 0.521 | 0.105 | 0.188 | 0.544 | 0.039 | 0.991 |

![Change in ROC AUC against the usual approach](approaches.png)

What each measure would have picked, looking only at these unseen people:

- **Brier score** would pick copies.
- **Sensitivity (recall)** would pick copies.
- **Specificity** would pick blends.
- **ROC AUC** would pick copies.
- **Net benefit** would pick blends.
- **Calibration slope** would pick thinned.
- **Expected / observed** would pick usual.
- **PR AUC** would pick copies.
- **Precision (PPV)** would pick blends.
- **NPV** would pick copies.
- **Log loss** would pick copies.
- **F2** would pick blends.
- **F1** would pick blends.
- **MCC** would pick copies.
- **Balanced accuracy** would pick copies.
- **Accuracy** would pick blends.

Ratios that were tried:

| Input | Why |
|---|---|
| burden | How many of high blood pressure, heart disease and current smoking someone has |

**Did it pay off?** On unseen people the playbook's choice was clearly better: the Brier score improved by +0.0014 (95% interval +0.0006 to +0.0022) and ROC AUC changed by +0.010, so the tuned model is used.

People with a predicted probability of 2% or more are flagged. The cut-off aims to catch 90% of cases.

## 5. Results

Nested 5-fold cross-validation.

| Measure | Value | 95% interval | What it answers | Role |
|---|---|---|---|---|
| Brier score | 0.050 |  | How far off is the probability a person sees? | decides |
| Sensitivity (recall) | 0.915 | 0.878 to 0.949 | Of the ill people, how many are caught? | cut-off and gate |
| Specificity | 0.516 | 0.500 to 0.530 | Of the healthy people, how many are left in peace? | gate |
| ROC AUC | 0.816 | 0.792 to 0.838 | Does an ill person get a higher score than a healthy one? | gate |
| Net benefit | 0.043 |  | Cases caught, minus the harm of false alarms at this cut-off | checked |
| Calibration slope | 0.950 |  | Are risks spread correctly? 1 is right | checked |
| Expected / observed | 0.981 |  | Is the overall risk right? 1 is right | checked |
| PR AUC | 0.234 |  | How clean are the alarms when the condition is rare? | checked |
| Precision (PPV) | 0.104 |  | If flagged, how likely is it true? Depends on how common the condition is | logged |
| NPV | 0.990 |  | If cleared, how likely is that true? Depends on how common the condition is | logged |
| Log loss | 0.183 |  | Like Brier, but punishes confident mistakes harder | logged |
| F2 | 0.358 |  | Precision and recall, with recall counted more | logged |
| F1 | 0.187 |  | Precision and recall in one number. Ignores the healthy people cleared | logged |
| MCC | 0.202 |  | Agreement between flag and truth | logged |
| Balanced accuracy | 0.716 |  | Average of sensitivity and specificity | logged |
| Accuracy | 0.539 |  | Share of right answers. High for a rare condition even if everyone is cleared | logged |

|  | Flagged | Cleared |
|---|---|---|
| Has it | 226 | 21 |
| Healthy | 1939 | 2068 |

![ROC curve and calibration](performance.png)

PPV, NPV and accuracy depend on how common the condition is. In the general public PPV would be lower.

![Importance of each input](importance.png)

| Group | People | ROC AUC | Sensitivity | Specificity |
|---|---|---|---|---|
| Female | 2576 | 0.818 | 0.906 | 0.549 |
| Male | 1677 | 0.812 | 0.926 | 0.465 |

## 6. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| ROC AUC | at least 0.7 | 0.816 | passed |
| Sensitivity (cases caught) | at least 0.8 | 0.915 | passed |
| Specificity (healthy cleared) | at least 0.3 | 0.516 | passed |
| Brier skill (0 is guessing) | at least 0.0 | 0.092 | passed |

## 7. Limits

- Age does nearly all the work: on its own it separates the groups almost as well as everything together.
- The data shows who had already had a stroke, not who will have one.
- Its makers do not say which hospital or country it comes from.

## 8. Rebuild

```bash
cd ml && dvc repro report@stroke-risk
```
