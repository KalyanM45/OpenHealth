# Extreme values

**What should happen to outliers?**

An outlier can be a typing mistake or a very sick person. In medicine the second is common, and those people matter most. Linear models are pulled towards extremes; trees hardly notice them.

## What we learned

- Removing people with extreme values never helped and was clearly worse in 3 of 10 comparisons. In medicine they are often the sick ones.
- Robust scaling was better for logistic regression on 4 of 5 datasets, though two of those gains are very small.
- Gradient boosting hardly noticed the extremes.

**In the trainer:** Keep everyone. Try robust scaling, and pulling extremes in, next to the plain version.

## What we tried

| Option | What it does |
|---|---|
| Leave them | No change |
| Pull them in | Move values beyond the 1st and 99th percentile to that edge |
| Robust scaling | Scale by the median and middle spread |
| Remove the people | Leave people with an extreme value out of training |

## Tested on

Datasets with at least one input with 2% of values far outside the usual range (three times the middle spread): Breast cancer cells, Liver disease, Parkinson's disease, Hepatitis C, Underactive thyroid.

## Results

![Extreme values](result.png)

- **Pull them in**: better in 1, worse in 1, no clear difference in 8 of 10 comparisons.
- **Robust scaling**: better in 2, worse in 0, no clear difference in 3 of 5 comparisons.
- **Remove the people**: better in 0, worse in 3, no clear difference in 7 of 10 comparisons.

### Logistic regression

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Breast cancer cells | Leave them | 0.994 |  | 0.023 |  |
| Breast cancer cells | Pull them in | 0.995 | +0.001 (-0.000 to +0.002) | 0.021 | no clear difference |
| Breast cancer cells | Robust scaling | 0.996 | +0.001 (+0.000 to +0.003) | 0.021 | no clear difference |
| Breast cancer cells | Remove the people | 0.995 | +0.000 (-0.000 to +0.001) | 0.023 | no clear difference |
| Liver disease | Leave them | 0.751 |  | 0.172 |  |
| Liver disease | Pull them in | 0.752 | +0.001 (-0.003 to +0.006) | 0.172 | no clear difference |
| Liver disease | Robust scaling | 0.749 | -0.002 (-0.008 to +0.004) | 0.172 | no clear difference |
| Liver disease | Remove the people | 0.748 | -0.004 (-0.008 to +0.001) | 0.173 | no clear difference |
| Parkinson's disease | Leave them | 0.640 |  | 0.181 |  |
| Parkinson's disease | Pull them in | 0.637 | -0.003 (-0.007 to +0.002) | 0.182 | no clear difference |
| Parkinson's disease | Robust scaling | 0.665 | +0.025 (+0.002 to +0.050) | 0.171 | **better** |
| Parkinson's disease | Remove the people | 0.626 | -0.014 (-0.033 to +0.009) | 0.184 | no clear difference |
| Hepatitis C | Leave them | 0.971 |  | 0.033 |  |
| Hepatitis C | Pull them in | 0.954 | -0.017 (-0.037 to -0.003) | 0.036 | **worse** |
| Hepatitis C | Robust scaling | 0.974 | +0.003 (+0.000 to +0.006) | 0.031 | no clear difference |
| Hepatitis C | Remove the people | 0.913 | -0.058 (-0.108 to -0.013) | 0.038 | **worse** |
| Underactive thyroid | Leave them | 0.980 |  | 0.029 |  |
| Underactive thyroid | Pull them in | 0.986 | +0.006 (+0.003 to +0.010) | 0.023 | **better** |
| Underactive thyroid | Robust scaling | 0.990 | +0.010 (+0.002 to +0.019) | 0.028 | **better** |
| Underactive thyroid | Remove the people | 0.981 | +0.002 (-0.007 to +0.011) | 0.037 | no clear difference |

### Gradient boosting

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Breast cancer cells | Leave them | 0.992 |  | 0.026 |  |
| Breast cancer cells | Pull them in | 0.992 | +0.000 (-0.000 to +0.000) | 0.026 | no clear difference |
| Breast cancer cells | Remove the people | 0.992 | -0.000 (-0.001 to +0.002) | 0.027 | no clear difference |
| Liver disease | Leave them | 0.722 |  | 0.187 |  |
| Liver disease | Pull them in | 0.722 | -0.000 (-0.001 to +0.000) | 0.187 | no clear difference |
| Liver disease | Remove the people | 0.708 | -0.014 (-0.028 to -0.001) | 0.190 | **worse** |
| Parkinson's disease | Leave them | 0.653 |  | 0.177 |  |
| Parkinson's disease | Pull them in | 0.653 | +0.000 (+0.000 to +0.000) | 0.177 | no clear difference |
| Parkinson's disease | Remove the people | 0.628 | -0.026 (-0.048 to -0.008) | 0.194 | **worse** |
| Hepatitis C | Leave them | 0.990 |  | 0.016 |  |
| Hepatitis C | Pull them in | 0.990 | +0.000 (-0.000 to +0.001) | 0.016 | no clear difference |
| Hepatitis C | Remove the people | 0.984 | -0.006 (-0.013 to +0.001) | 0.035 | no clear difference |
| Underactive thyroid | Leave them | 0.998 |  | 0.004 |  |
| Underactive thyroid | Pull them in | 0.997 | -0.000 (-0.001 to +0.000) | 0.004 | no clear difference |
| Underactive thyroid | Remove the people | 0.998 | +0.000 (-0.001 to +0.001) | 0.006 | no clear difference |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@extreme-values playbook-pages
```
