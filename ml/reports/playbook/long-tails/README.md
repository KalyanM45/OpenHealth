# Long tails

**Should skewed values be reshaped?**

Many lab values are skewed: most people sit close together and a few are far above. A linear model then spends its effort on those few. A tree only asks whether a value is above or below a line, so reshaping should not matter to it.

## What we learned

- Gradient boosting gave practically the same answer whatever the scale, as expected of trees.
- Logistic regression gained from a log scale on the hepatitis C and thyroid data, where lab values run to many times the usual.
- It is not always safe. Bell-shaping every input made the spine model clearly worse.

**In the trainer:** Try a log scale on inputs with a long tail, next to the plain version. Never apply it blindly.

## What we tried

| Option | What it does |
|---|---|
| As measured | No change |
| Log scale | Logarithm of inputs with a long upper tail |
| Yeo-Johnson | Finds a power for every input that makes it bell-shaped |
| Ranks | Replaces each value by its rank |

## Tested on

Datasets with at least one input with a skew of 2 or more: Diabetes, Breast cancer cells, Liver disease, Parkinson's disease, Spine conditions, Hepatitis C, Underactive thyroid.

## Results

![Long tails](result.png)

- **Log scale**: better in 2, worse in 1, no clear difference in 11 of 14 comparisons.
- **Yeo-Johnson**: better in 2, worse in 2, no clear difference in 10 of 14 comparisons.
- **Ranks**: better in 1, worse in 1, no clear difference in 12 of 14 comparisons.

### Logistic regression

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Diabetes | As measured | 0.832 |  | 0.158 |  |
| Diabetes | Log scale | 0.833 | +0.000 (-0.001 to +0.002) | 0.158 | no clear difference |
| Diabetes | Yeo-Johnson | 0.839 | +0.007 (+0.001 to +0.014) | 0.155 | **better** |
| Diabetes | Ranks | 0.831 | -0.001 (-0.011 to +0.009) | 0.159 | no clear difference |
| Breast cancer cells | As measured | 0.994 |  | 0.023 |  |
| Breast cancer cells | Log scale | 0.995 | +0.001 (-0.000 to +0.003) | 0.022 | no clear difference |
| Breast cancer cells | Yeo-Johnson | 0.995 | +0.001 (-0.000 to +0.002) | 0.021 | no clear difference |
| Breast cancer cells | Ranks | 0.994 | -0.000 (-0.002 to +0.002) | 0.023 | no clear difference |
| Liver disease | As measured | 0.751 |  | 0.172 |  |
| Liver disease | Log scale | 0.755 | +0.004 (-0.008 to +0.017) | 0.172 | no clear difference |
| Liver disease | Yeo-Johnson | 0.754 | +0.003 (-0.013 to +0.021) | 0.174 | no clear difference |
| Liver disease | Ranks | 0.752 | +0.001 (-0.017 to +0.021) | 0.176 | no clear difference |
| Parkinson's disease | As measured | 0.640 |  | 0.181 |  |
| Parkinson's disease | Log scale | 0.632 | -0.008 (-0.017 to -0.001) | 0.183 | **worse** |
| Parkinson's disease | Yeo-Johnson | 0.622 | -0.018 (-0.037 to -0.000) | 0.186 | **worse** |
| Parkinson's disease | Ranks | 0.659 | +0.019 (-0.009 to +0.051) | 0.180 | no clear difference |
| Spine conditions | As measured | 0.931 |  | 0.104 |  |
| Spine conditions | Log scale | 0.931 | +0.000 (+0.000 to +0.000) | 0.104 | no clear difference |
| Spine conditions | Yeo-Johnson | 0.905 | -0.026 (-0.040 to -0.015) | 0.122 | **worse** |
| Spine conditions | Ranks | 0.897 | -0.035 (-0.053 to -0.019) | 0.126 | **worse** |
| Hepatitis C | As measured | 0.971 |  | 0.033 |  |
| Hepatitis C | Log scale | 0.981 | +0.009 (+0.003 to +0.017) | 0.021 | **better** |
| Hepatitis C | Yeo-Johnson | 0.979 | +0.007 (-0.007 to +0.023) | 0.020 | no clear difference |
| Hepatitis C | Ranks | 0.975 | +0.004 (-0.015 to +0.021) | 0.020 | no clear difference |
| Underactive thyroid | As measured | 0.980 |  | 0.029 |  |
| Underactive thyroid | Log scale | 0.991 | +0.012 (+0.005 to +0.018) | 0.013 | **better** |
| Underactive thyroid | Yeo-Johnson | 0.994 | +0.014 (+0.006 to +0.024) | 0.013 | **better** |
| Underactive thyroid | Ranks | 0.994 | +0.014 (+0.005 to +0.023) | 0.014 | **better** |

### Gradient boosting

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Diabetes | As measured | 0.826 |  | 0.162 |  |
| Diabetes | Log scale | 0.826 | -0.000 (-0.001 to -0.000) | 0.162 | no clear difference |
| Diabetes | Yeo-Johnson | 0.826 | -0.000 (-0.001 to +0.001) | 0.162 | no clear difference |
| Diabetes | Ranks | 0.827 | +0.000 (-0.001 to +0.001) | 0.162 | no clear difference |
| Breast cancer cells | As measured | 0.992 |  | 0.026 |  |
| Breast cancer cells | Log scale | 0.992 | +0.000 (-0.000 to +0.000) | 0.026 | no clear difference |
| Breast cancer cells | Yeo-Johnson | 0.992 | +0.000 (-0.000 to +0.000) | 0.026 | no clear difference |
| Breast cancer cells | Ranks | 0.992 | +0.000 (-0.000 to +0.000) | 0.026 | no clear difference |
| Liver disease | As measured | 0.722 |  | 0.187 |  |
| Liver disease | Log scale | 0.721 | -0.001 (-0.002 to +0.000) | 0.187 | no clear difference |
| Liver disease | Yeo-Johnson | 0.722 | -0.001 (-0.002 to +0.000) | 0.187 | no clear difference |
| Liver disease | Ranks | 0.722 | -0.000 (-0.001 to +0.000) | 0.187 | no clear difference |
| Parkinson's disease | As measured | 0.653 |  | 0.177 |  |
| Parkinson's disease | Log scale | 0.653 | +0.000 (+0.000 to +0.000) | 0.177 | no clear difference |
| Parkinson's disease | Yeo-Johnson | 0.653 | +0.000 (+0.000 to +0.000) | 0.177 | no clear difference |
| Parkinson's disease | Ranks | 0.654 | +0.001 (-0.001 to +0.002) | 0.177 | no clear difference |
| Spine conditions | As measured | 0.912 |  | 0.116 |  |
| Spine conditions | Log scale | 0.912 | +0.000 (+0.000 to +0.000) | 0.116 | no clear difference |
| Spine conditions | Yeo-Johnson | 0.912 | +0.000 (-0.000 to +0.000) | 0.116 | no clear difference |
| Spine conditions | Ranks | 0.912 | +0.000 (-0.000 to +0.001) | 0.116 | no clear difference |
| Hepatitis C | As measured | 0.990 |  | 0.016 |  |
| Hepatitis C | Log scale | 0.990 | +0.000 (-0.000 to +0.000) | 0.016 | no clear difference |
| Hepatitis C | Yeo-Johnson | 0.990 | +0.000 (-0.000 to +0.000) | 0.016 | no clear difference |
| Hepatitis C | Ranks | 0.990 | +0.000 (-0.000 to +0.000) | 0.016 | no clear difference |
| Underactive thyroid | As measured | 0.998 |  | 0.004 |  |
| Underactive thyroid | Log scale | 0.998 | +0.000 (-0.000 to +0.000) | 0.004 | no clear difference |
| Underactive thyroid | Yeo-Johnson | 0.998 | -0.000 (-0.000 to +0.000) | 0.004 | no clear difference |
| Underactive thyroid | Ranks | 0.998 | -0.000 (-0.000 to +0.000) | 0.004 | no clear difference |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@long-tails playbook-pages
```
