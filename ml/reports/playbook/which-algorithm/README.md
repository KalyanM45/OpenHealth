# Which algorithm

**Is there one best algorithm?**

Each kind of model makes its own assumption: a straight line, similar neighbours, or many small trees. Which one fits depends on the data. All are compared with logistic regression, the simplest.

## What we learned

- Logistic regression was as good as anything on 6 of 8 datasets, and the most complex models were clearly worse on some.
- Trees and support vector machines were clearly better for hepatitis C and thyroid, which are not straight-line problems.
- Naive Bayes and nearest neighbours were never clearly better, so the trainer leaves them out.

**In the trainer:** Try logistic regression, support vector machine, random forest, extra trees and gradient boosting on every large enough dataset.

## What we tried

| Option | What it does |
|---|---|
| Logistic regression | A weighted sum |
| Naive Bayes | Treats every input as independent |
| Nearest neighbours | Looks at the 15 most similar people |
| Support vector machine | The widest gap between the groups |
| Random forest | The average of 200 separate trees |
| Extra trees | Like a forest, with random splits |
| Gradient boosting | Trees that each correct the last |

## Tested on

Tested on every dataset, with standard settings.

## Results

![Which algorithm](result.png)

- **Naive Bayes**: better in 0, worse in 6, no clear difference in 2 of 8 comparisons.
- **Nearest neighbours**: better in 0, worse in 4, no clear difference in 4 of 8 comparisons.
- **Support vector machine**: better in 2, worse in 1, no clear difference in 5 of 8 comparisons.
- **Random forest**: better in 1, worse in 0, no clear difference in 7 of 8 comparisons.
- **Extra trees**: better in 2, worse in 1, no clear difference in 5 of 8 comparisons.
- **Gradient boosting**: better in 2, worse in 2, no clear difference in 4 of 8 comparisons.

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Coronary heart disease | Logistic regression | 0.899 |  | 0.124 |  |
| Coronary heart disease | Naive Bayes | 0.889 | -0.010 (-0.026 to +0.003) | 0.141 | no clear difference |
| Coronary heart disease | Nearest neighbours | 0.892 | -0.007 (-0.022 to +0.010) | 0.129 | no clear difference |
| Coronary heart disease | Support vector machine | 0.891 | -0.008 (-0.020 to +0.005) | 0.127 | no clear difference |
| Coronary heart disease | Random forest | 0.905 | +0.005 (-0.011 to +0.025) | 0.127 | no clear difference |
| Coronary heart disease | Extra trees | 0.908 | +0.009 (-0.006 to +0.026) | 0.129 | no clear difference |
| Coronary heart disease | Gradient boosting | 0.891 | -0.009 (-0.027 to +0.011) | 0.132 | no clear difference |
| Diabetes | Logistic regression | 0.832 |  | 0.158 |  |
| Diabetes | Naive Bayes | 0.814 | -0.018 (-0.033 to -0.005) | 0.184 | **worse** |
| Diabetes | Nearest neighbours | 0.821 | -0.011 (-0.032 to +0.006) | 0.162 | no clear difference |
| Diabetes | Support vector machine | 0.822 | -0.010 (-0.025 to +0.003) | 0.164 | no clear difference |
| Diabetes | Random forest | 0.834 | +0.002 (-0.012 to +0.016) | 0.157 | no clear difference |
| Diabetes | Extra trees | 0.841 | +0.009 (-0.002 to +0.019) | 0.168 | no clear difference |
| Diabetes | Gradient boosting | 0.826 | -0.006 (-0.021 to +0.011) | 0.162 | no clear difference |
| Breast cancer cells | Logistic regression | 0.994 |  | 0.023 |  |
| Breast cancer cells | Naive Bayes | 0.980 | -0.015 (-0.024 to -0.006) | 0.069 | **worse** |
| Breast cancer cells | Nearest neighbours | 0.985 | -0.009 (-0.019 to -0.003) | 0.041 | **worse** |
| Breast cancer cells | Support vector machine | 0.993 | -0.001 (-0.004 to +0.001) | 0.025 | no clear difference |
| Breast cancer cells | Random forest | 0.992 | -0.002 (-0.007 to +0.002) | 0.035 | no clear difference |
| Breast cancer cells | Extra trees | 0.992 | -0.002 (-0.006 to +0.000) | 0.045 | no clear difference |
| Breast cancer cells | Gradient boosting | 0.992 | -0.002 (-0.007 to +0.001) | 0.026 | no clear difference |
| Liver disease | Logistic regression | 0.751 |  | 0.172 |  |
| Liver disease | Naive Bayes | 0.726 | -0.025 (-0.048 to -0.002) | 0.420 | **worse** |
| Liver disease | Nearest neighbours | 0.673 | -0.078 (-0.112 to -0.043) | 0.194 | **worse** |
| Liver disease | Support vector machine | 0.647 | -0.105 (-0.132 to -0.073) | 0.201 | **worse** |
| Liver disease | Random forest | 0.727 | -0.024 (-0.047 to +0.001) | 0.180 | no clear difference |
| Liver disease | Extra trees | 0.740 | -0.011 (-0.031 to +0.009) | 0.177 | no clear difference |
| Liver disease | Gradient boosting | 0.722 | -0.029 (-0.056 to -0.003) | 0.187 | **worse** |
| Parkinson's disease | Logistic regression | 0.640 |  | 0.181 |  |
| Parkinson's disease | Naive Bayes | 0.657 | +0.017 (-0.040 to +0.068) | 0.217 | no clear difference |
| Parkinson's disease | Nearest neighbours | 0.617 | -0.023 (-0.126 to +0.066) | 0.176 | no clear difference |
| Parkinson's disease | Support vector machine | 0.600 | -0.040 (-0.157 to +0.081) | 0.179 | no clear difference |
| Parkinson's disease | Random forest | 0.661 | +0.021 (-0.065 to +0.107) | 0.163 | no clear difference |
| Parkinson's disease | Extra trees | 0.636 | -0.004 (-0.073 to +0.070) | 0.165 | no clear difference |
| Parkinson's disease | Gradient boosting | 0.653 | +0.013 (-0.062 to +0.094) | 0.177 | no clear difference |
| Spine conditions | Logistic regression | 0.931 |  | 0.104 |  |
| Spine conditions | Naive Bayes | 0.879 | -0.052 (-0.085 to -0.021) | 0.187 | **worse** |
| Spine conditions | Nearest neighbours | 0.897 | -0.034 (-0.061 to -0.014) | 0.123 | **worse** |
| Spine conditions | Support vector machine | 0.925 | -0.006 (-0.024 to +0.012) | 0.101 | no clear difference |
| Spine conditions | Random forest | 0.923 | -0.008 (-0.027 to +0.009) | 0.106 | no clear difference |
| Spine conditions | Extra trees | 0.906 | -0.025 (-0.049 to -0.006) | 0.151 | **worse** |
| Spine conditions | Gradient boosting | 0.912 | -0.019 (-0.039 to -0.001) | 0.116 | **worse** |
| Hepatitis C | Logistic regression | 0.971 |  | 0.033 |  |
| Hepatitis C | Naive Bayes | 0.940 | -0.031 (-0.054 to -0.013) | 0.062 | **worse** |
| Hepatitis C | Nearest neighbours | 0.937 | -0.034 (-0.076 to +0.004) | 0.061 | no clear difference |
| Hepatitis C | Support vector machine | 0.988 | +0.016 (+0.002 to +0.037) | 0.025 | **better** |
| Hepatitis C | Random forest | 0.981 | +0.009 (-0.003 to +0.021) | 0.029 | no clear difference |
| Hepatitis C | Extra trees | 0.985 | +0.014 (+0.003 to +0.028) | 0.056 | **better** |
| Hepatitis C | Gradient boosting | 0.990 | +0.019 (+0.003 to +0.040) | 0.016 | **better** |
| Underactive thyroid | Logistic regression | 0.980 |  | 0.029 |  |
| Underactive thyroid | Naive Bayes | 0.904 | -0.076 (-0.090 to -0.062) | 0.741 | **worse** |
| Underactive thyroid | Nearest neighbours | 0.864 | -0.116 (-0.139 to -0.092) | 0.045 | **worse** |
| Underactive thyroid | Support vector machine | 0.995 | +0.016 (+0.007 to +0.026) | 0.013 | **better** |
| Underactive thyroid | Random forest | 0.999 | +0.019 (+0.011 to +0.029) | 0.007 | **better** |
| Underactive thyroid | Extra trees | 0.996 | +0.017 (+0.008 to +0.026) | 0.030 | **better** |
| Underactive thyroid | Gradient boosting | 0.998 | +0.018 (+0.009 to +0.028) | 0.004 | **better** |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@which-algorithm playbook-pages
```
