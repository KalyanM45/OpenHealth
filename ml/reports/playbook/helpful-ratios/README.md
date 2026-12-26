# Helpful ratios

**Do ratios that doctors use help the model?**

Feature engineering adds inputs worked out from others, such as AST divided by ALT. It helps when a model cannot find the combination on its own, and adds noise when it can.

## What we learned

- None of 16 comparisons changed clearly. The models already get what they need from the separate values.
- A ratio that makes sense to a doctor is not automatically news to a model.

**In the trainer:** Let ratios compete, and use them only if they win.

## What we tried

| Option | What it does |
|---|---|
| Plain inputs | No change |
| With ratios | Adds the ratios listed in each model's report |

## Tested on

Tested on every dataset.

## Results

![Helpful ratios](result.png)

- **With ratios**: better in 0, worse in 0, no clear difference in 16 of 16 comparisons.

### Logistic regression

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Coronary heart disease | Plain inputs | 0.899 |  | 0.124 |  |
| Coronary heart disease | With ratios | 0.899 | -0.000 (-0.001 to +0.001) | 0.125 | no clear difference |
| Diabetes | Plain inputs | 0.832 |  | 0.158 |  |
| Diabetes | With ratios | 0.832 | -0.001 (-0.002 to +0.001) | 0.158 | no clear difference |
| Breast cancer cells | Plain inputs | 0.994 |  | 0.023 |  |
| Breast cancer cells | With ratios | 0.994 | -0.000 (-0.002 to +0.001) | 0.023 | no clear difference |
| Liver disease | Plain inputs | 0.751 |  | 0.172 |  |
| Liver disease | With ratios | 0.750 | -0.001 (-0.007 to +0.006) | 0.172 | no clear difference |
| Parkinson's disease | Plain inputs | 0.640 |  | 0.181 |  |
| Parkinson's disease | With ratios | 0.633 | -0.007 (-0.024 to +0.001) | 0.182 | no clear difference |
| Spine conditions | Plain inputs | 0.931 |  | 0.104 |  |
| Spine conditions | With ratios | 0.931 | +0.000 (-0.003 to +0.004) | 0.104 | no clear difference |
| Hepatitis C | Plain inputs | 0.971 |  | 0.033 |  |
| Hepatitis C | With ratios | 0.973 | +0.002 (-0.014 to +0.014) | 0.029 | no clear difference |
| Underactive thyroid | Plain inputs | 0.980 |  | 0.029 |  |
| Underactive thyroid | With ratios | 0.982 | +0.003 (-0.001 to +0.007) | 0.026 | no clear difference |

### Gradient boosting

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Coronary heart disease | Plain inputs | 0.891 |  | 0.132 |  |
| Coronary heart disease | With ratios | 0.894 | +0.004 (-0.004 to +0.013) | 0.129 | no clear difference |
| Diabetes | Plain inputs | 0.826 |  | 0.162 |  |
| Diabetes | With ratios | 0.825 | -0.002 (-0.009 to +0.005) | 0.162 | no clear difference |
| Breast cancer cells | Plain inputs | 0.992 |  | 0.026 |  |
| Breast cancer cells | With ratios | 0.992 | +0.000 (-0.001 to +0.001) | 0.026 | no clear difference |
| Liver disease | Plain inputs | 0.722 |  | 0.187 |  |
| Liver disease | With ratios | 0.723 | +0.001 (-0.011 to +0.013) | 0.186 | no clear difference |
| Parkinson's disease | Plain inputs | 0.653 |  | 0.177 |  |
| Parkinson's disease | With ratios | 0.656 | +0.002 (-0.006 to +0.013) | 0.175 | no clear difference |
| Spine conditions | Plain inputs | 0.912 |  | 0.116 |  |
| Spine conditions | With ratios | 0.912 | -0.000 (-0.008 to +0.009) | 0.118 | no clear difference |
| Hepatitis C | Plain inputs | 0.990 |  | 0.016 |  |
| Hepatitis C | With ratios | 0.991 | +0.001 (-0.004 to +0.006) | 0.014 | no clear difference |
| Underactive thyroid | Plain inputs | 0.998 |  | 0.004 |  |
| Underactive thyroid | With ratios | 0.998 | +0.000 (-0.000 to +0.001) | 0.005 | no clear difference |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@helpful-ratios playbook-pages
```
