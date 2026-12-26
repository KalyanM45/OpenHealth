# Tuning

**Does searching for better settings pay off?**

Every algorithm has settings. Trying many finds better ones, but also luckier ones: the winner's own score is too good, because it was picked for being high. Only people outside the search show the real gain.

## What we learned

- Tuning gradient boosting was not clearly better on any of 8 datasets, and clearly worse for hepatitis C.
- The winner's score in the search was on average 0.01 to 0.02 higher than what unseen people showed. Without a search there was no such gap.
- Reporting the search's own score is the most common way to fool yourself.

**In the trainer:** Keep the search small, prefer the standard settings when it is close, and score the winner on people the search never saw.

## Tested on

Tested on every dataset, with gradient boosting, the algorithm with the most settings.

## Results

![Tuning](result.png)

- **5 settings tried**: better in 0, worse in 1, no clear difference in 7 of 8 comparisons.
- **30 settings tried**: better in 0, worse in 1, no clear difference in 7 of 8 comparisons.

### Gradient boosting

| Dataset | Option | ROC AUC | Change | Brier | Score in the search |  |
|---|---|---|---|---|---|---|
| Coronary heart disease | Standard settings | 0.896 |  | 0.130 | 0.881 |  |
| Coronary heart disease | 5 settings tried | 0.903 | +0.007 (-0.013 to +0.027) | 0.127 | 0.888 | no clear difference |
| Coronary heart disease | 30 settings tried | 0.898 | +0.002 (-0.013 to +0.015) | 0.128 | 0.896 | no clear difference |
| Diabetes | Standard settings | 0.823 |  | 0.162 | 0.828 |  |
| Diabetes | 5 settings tried | 0.817 | -0.006 (-0.018 to +0.004) | 0.161 | 0.836 | no clear difference |
| Diabetes | 30 settings tried | 0.821 | -0.003 (-0.014 to +0.006) | 0.160 | 0.838 | no clear difference |
| Breast cancer cells | Standard settings | 0.993 |  | 0.022 | 0.987 |  |
| Breast cancer cells | 5 settings tried | 0.994 | +0.001 (-0.003 to +0.005) | 0.021 | 0.990 | no clear difference |
| Breast cancer cells | 30 settings tried | 0.994 | +0.001 (-0.001 to +0.004) | 0.021 | 0.991 | no clear difference |
| Liver disease | Standard settings | 0.707 |  | 0.191 | 0.707 |  |
| Liver disease | 5 settings tried | 0.722 | +0.015 (-0.002 to +0.031) | 0.179 | 0.728 | no clear difference |
| Liver disease | 30 settings tried | 0.718 | +0.011 (-0.007 to +0.026) | 0.180 | 0.729 | no clear difference |
| Parkinson's disease | Standard settings | 0.667 |  | 0.188 | 0.668 |  |
| Parkinson's disease | 5 settings tried | 0.612 | -0.055 (-0.180 to +0.074) | 0.223 | 0.711 | no clear difference |
| Parkinson's disease | 30 settings tried | 0.702 | +0.035 (-0.055 to +0.122) | 0.192 | 0.738 | no clear difference |
| Spine conditions | Standard settings | 0.904 |  | 0.123 | 0.915 |  |
| Spine conditions | 5 settings tried | 0.903 | -0.001 (-0.010 to +0.008) | 0.120 | 0.920 | no clear difference |
| Spine conditions | 30 settings tried | 0.905 | +0.001 (-0.011 to +0.013) | 0.116 | 0.924 | no clear difference |
| Hepatitis C | Standard settings | 0.989 |  | 0.017 | 0.988 |  |
| Hepatitis C | 5 settings tried | 0.969 | -0.019 (-0.040 to -0.001) | 0.018 | 0.990 | **worse** |
| Hepatitis C | 30 settings tried | 0.967 | -0.022 (-0.043 to -0.001) | 0.019 | 0.990 | **worse** |
| Underactive thyroid | Standard settings | 0.999 |  | 0.004 | 0.997 |  |
| Underactive thyroid | 5 settings tried | 0.998 | -0.001 (-0.002 to +0.000) | 0.004 | 0.998 | no clear difference |
| Underactive thyroid | 30 settings tried | 0.997 | -0.002 (-0.005 to +0.000) | 0.004 | 0.998 | no clear difference |

## How it was measured

5-fold cross-validation. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@tuning playbook-pages
```
