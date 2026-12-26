# Uneven groups

**Does balancing the classes help?**

When one person in twelve is ill, a model that always says healthy is right 92% of the time. The usual advice is to balance the groups. But the 50% cut-off is the real problem there, and it can simply be moved. This project always sets the cut-off itself.

## What we learned

- Balancing makes a model catch more at a 50% cut-off, which looks like progress. Moving the cut-off does that too.
- It rarely improved how well people are ranked, in 6 of 32 comparisons, and by 0.007 except on the tiny Parkinson's data.
- It distorts the probability. For hepatitis C the average rose from 12%, which is correct, to about 20%. The app shows that number.
- Throwing away people from the larger group gave the worst probabilities on the two datasets with a rare condition.

**In the trainer:** Do not balance. Set the cut-off to catch 90% of cases, and judge by ROC AUC, PR AUC and Brier instead of accuracy.

## What we tried

| Option | What it does |
|---|---|
| As they are | No balancing; the cut-off is set afterwards |
| Class weights | Mistakes on the rare group count more |
| Copies | Repeat people from the rare group (oversampling) |
| Blends | Invent people between two similar rare ones (SMOTE) |
| Thinned out | Drop people from the common group (undersampling) |

## Tested on

Datasets with fewer than 30% of people in the smaller group: Liver disease, Parkinson's disease, Hepatitis C, Underactive thyroid.

## Results

![Uneven groups](result.png)

- **Class weights**: better in 2, worse in 0, no clear difference in 6 of 8 comparisons.
- **Copies**: better in 2, worse in 0, no clear difference in 6 of 8 comparisons.
- **Blends**: better in 1, worse in 0, no clear difference in 7 of 8 comparisons.
- **Thinned out**: better in 1, worse in 1, no clear difference in 6 of 8 comparisons.

### Logistic regression

| Dataset | Option | ROC AUC | Change | Brier | Caught at a 50% cut-off | Average probability |  |
|---|---|---|---|---|---|---|---|
| Liver disease | As they are | 0.751 |  | 0.172 | 0.924 | 0.711 |  |
| Liver disease | Class weights | 0.752 | +0.001 (-0.001 to +0.003) | 0.203 | 0.558 | 0.548 | no clear difference |
| Liver disease | Copies | 0.751 | -0.000 (-0.004 to +0.004) | 0.203 | 0.570 | 0.552 | no clear difference |
| Liver disease | Blends | 0.753 | +0.002 (-0.002 to +0.007) | 0.201 | 0.579 | 0.558 | no clear difference |
| Liver disease | Thinned out | 0.755 | +0.004 (-0.002 to +0.011) | 0.204 | 0.554 | 0.542 | no clear difference |
| Parkinson's disease | As they are | 0.640 |  | 0.181 | 0.896 | 0.760 |  |
| Parkinson's disease | Class weights | 0.642 | +0.002 (-0.014 to +0.015) | 0.226 | 0.719 | 0.639 | no clear difference |
| Parkinson's disease | Copies | 0.633 | -0.007 (-0.034 to +0.021) | 0.231 | 0.712 | 0.642 | no clear difference |
| Parkinson's disease | Blends | 0.618 | -0.022 (-0.053 to +0.000) | 0.239 | 0.712 | 0.646 | no clear difference |
| Parkinson's disease | Thinned out | 0.689 | +0.049 (+0.019 to +0.078) | 0.217 | 0.714 | 0.620 | **better** |
| Hepatitis C | As they are | 0.971 |  | 0.033 | 0.680 | 0.120 |  |
| Hepatitis C | Class weights | 0.968 | -0.004 (-0.014 to +0.003) | 0.042 | 0.858 | 0.201 | no clear difference |
| Hepatitis C | Copies | 0.970 | -0.002 (-0.011 to +0.005) | 0.041 | 0.862 | 0.192 | no clear difference |
| Hepatitis C | Blends | 0.966 | -0.005 (-0.017 to +0.004) | 0.039 | 0.871 | 0.183 | no clear difference |
| Hepatitis C | Thinned out | 0.967 | -0.004 (-0.010 to +0.001) | 0.053 | 0.867 | 0.240 | no clear difference |
| Underactive thyroid | As they are | 0.980 |  | 0.029 | 0.499 | 0.079 |  |
| Underactive thyroid | Class weights | 0.986 | +0.007 (+0.003 to +0.011) | 0.032 | 0.954 | 0.175 | **better** |
| Underactive thyroid | Copies | 0.986 | +0.007 (+0.003 to +0.011) | 0.028 | 0.969 | 0.160 | **better** |
| Underactive thyroid | Blends | 0.987 | +0.007 (+0.002 to +0.011) | 0.025 | 0.966 | 0.151 | **better** |
| Underactive thyroid | Thinned out | 0.981 | +0.001 (-0.004 to +0.007) | 0.064 | 0.895 | 0.245 | no clear difference |

### Random forest

| Dataset | Option | ROC AUC | Change | Brier | Caught at a 50% cut-off | Average probability |  |
|---|---|---|---|---|---|---|---|
| Liver disease | As they are | 0.727 |  | 0.180 | 0.867 | 0.710 |  |
| Liver disease | Class weights | 0.731 | +0.004 (-0.003 to +0.011) | 0.188 | 0.726 | 0.627 | no clear difference |
| Liver disease | Copies | 0.725 | -0.002 (-0.010 to +0.006) | 0.193 | 0.723 | 0.620 | no clear difference |
| Liver disease | Blends | 0.729 | +0.001 (-0.014 to +0.017) | 0.193 | 0.712 | 0.617 | no clear difference |
| Liver disease | Thinned out | 0.730 | +0.003 (-0.009 to +0.017) | 0.211 | 0.594 | 0.544 | no clear difference |
| Parkinson's disease | As they are | 0.661 |  | 0.163 | 0.943 | 0.763 |  |
| Parkinson's disease | Class weights | 0.669 | +0.008 (-0.007 to +0.025) | 0.168 | 0.905 | 0.713 | no clear difference |
| Parkinson's disease | Copies | 0.673 | +0.013 (-0.008 to +0.040) | 0.170 | 0.900 | 0.707 | no clear difference |
| Parkinson's disease | Blends | 0.648 | -0.012 (-0.033 to +0.005) | 0.175 | 0.891 | 0.705 | no clear difference |
| Parkinson's disease | Thinned out | 0.678 | +0.017 (-0.028 to +0.055) | 0.190 | 0.785 | 0.615 | no clear difference |
| Hepatitis C | As they are | 0.981 |  | 0.029 | 0.764 | 0.122 |  |
| Hepatitis C | Class weights | 0.988 | +0.007 (+0.001 to +0.015) | 0.028 | 0.916 | 0.162 | **better** |
| Hepatitis C | Copies | 0.988 | +0.007 (+0.002 to +0.015) | 0.026 | 0.911 | 0.158 | **better** |
| Hepatitis C | Blends | 0.988 | +0.007 (-0.001 to +0.018) | 0.029 | 0.920 | 0.173 | no clear difference |
| Hepatitis C | Thinned out | 0.982 | +0.002 (-0.008 to +0.014) | 0.064 | 0.951 | 0.272 | no clear difference |
| Underactive thyroid | As they are | 0.999 |  | 0.007 | 0.991 | 0.079 |  |
| Underactive thyroid | Class weights | 0.999 | -0.000 (-0.000 to +0.000) | 0.008 | 0.993 | 0.093 | no clear difference |
| Underactive thyroid | Copies | 0.999 | +0.000 (-0.000 to +0.000) | 0.007 | 0.993 | 0.091 | no clear difference |
| Underactive thyroid | Blends | 0.999 | +0.000 (+0.000 to +0.001) | 0.006 | 0.993 | 0.091 | no clear difference |
| Underactive thyroid | Thinned out | 0.997 | -0.002 (-0.004 to -0.001) | 0.022 | 0.993 | 0.142 | **worse** |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@uneven-groups playbook-pages
```
