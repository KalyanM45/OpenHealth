# Repeated information

**What if two inputs say the same?**

When inputs move together (multicollinearity), a linear model cannot tell which one matters. Its weights become unstable, even when its predictions stay fine.

## What we learned

- Dropping repeated inputs made no clear difference in any comparison. A shorter form for the same result is still worth having.
- Merging inputs (PCA) helped the tiny Parkinson's data and hurt the breast cancer data.
- Stronger regularisation showed the same split. It protects a small dataset and holds back a clear signal.

**In the trainer:** Try dropping repeats, and let the search choose how strongly to regularise.

## What we tried

| Option | What it does |
|---|---|
| Keep all | No change |
| Drop repeats | Keep one of each pair |
| Combine (PCA) | Merge inputs into a few independent ones |
| Hold back more | Stronger regularisation (ridge, C = 0.05) |

## Tested on

Datasets with at least one pair of inputs with a rank correlation of 0.9 or more: Breast cancer cells, Liver disease, Parkinson's disease.

## Results

![Repeated information](result.png)

- **Drop repeats**: better in 0, worse in 0, no clear difference in 6 of 6 comparisons.
- **Combine (PCA)**: better in 1, worse in 1, no clear difference in 4 of 6 comparisons.
- **Hold back more**: better in 1, worse in 1, no clear difference in 1 of 3 comparisons.

### Logistic regression

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Breast cancer cells | Keep all | 0.994 |  | 0.023 |  |
| Breast cancer cells | Drop repeats | 0.994 | +0.000 (-0.001 to +0.002) | 0.023 | no clear difference |
| Breast cancer cells | Combine (PCA) | 0.994 | -0.000 (-0.001 to +0.001) | 0.022 | no clear difference |
| Breast cancer cells | Hold back more | 0.992 | -0.002 (-0.004 to -0.001) | 0.036 | **worse** |
| Liver disease | Keep all | 0.751 |  | 0.172 |  |
| Liver disease | Drop repeats | 0.750 | -0.001 (-0.005 to +0.002) | 0.173 | no clear difference |
| Liver disease | Combine (PCA) | 0.750 | -0.001 (-0.006 to +0.004) | 0.173 | no clear difference |
| Liver disease | Hold back more | 0.743 | -0.008 (-0.021 to +0.003) | 0.176 | no clear difference |
| Parkinson's disease | Keep all | 0.640 |  | 0.181 |  |
| Parkinson's disease | Drop repeats | 0.640 | +0.000 (+0.000 to +0.000) | 0.181 | no clear difference |
| Parkinson's disease | Combine (PCA) | 0.672 | +0.032 (+0.003 to +0.091) | 0.167 | **better** |
| Parkinson's disease | Hold back more | 0.683 | +0.043 (+0.019 to +0.072) | 0.157 | **better** |

### Random forest

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Breast cancer cells | Keep all | 0.992 |  | 0.035 |  |
| Breast cancer cells | Drop repeats | 0.992 | -0.001 (-0.003 to +0.001) | 0.036 | no clear difference |
| Breast cancer cells | Combine (PCA) | 0.984 | -0.008 (-0.015 to -0.002) | 0.055 | **worse** |
| Liver disease | Keep all | 0.727 |  | 0.180 |  |
| Liver disease | Drop repeats | 0.725 | -0.002 (-0.009 to +0.004) | 0.181 | no clear difference |
| Liver disease | Combine (PCA) | 0.711 | -0.017 (-0.046 to +0.016) | 0.184 | no clear difference |
| Parkinson's disease | Keep all | 0.661 |  | 0.163 |  |
| Parkinson's disease | Drop repeats | 0.661 | +0.000 (+0.000 to +0.000) | 0.163 | no clear difference |
| Parkinson's disease | Combine (PCA) | 0.650 | -0.011 (-0.090 to +0.080) | 0.166 | no clear difference |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@repeated-information playbook-pages
```
