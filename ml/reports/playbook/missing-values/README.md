# Missing values

**What should go in the gaps?**

Not everybody had every test. Most models cannot read a gap, and dropping those people throws away data and changes who the model learns from. A gap can also carry meaning: doctors order tests for people they worry about.

## What we learned

- No option clearly beat filling with the median.
- Guessing gaps from similar people or from other inputs was clearly worse on the thyroid data, and made no clear difference for diabetes.
- Gradient boosting did as well with the gaps left empty.

**In the trainer:** Fill with the median. When gaps are common, also try marking them.

## What we tried

| Option | What it does |
|---|---|
| Median | Fill with the middle value of the training people |
| Median and a flag | Also tell the model that the value was missing |
| Similar people | Average of the 10 most similar people (KNN) |
| Predicted | Predict each gap from the other inputs (iterative imputer) |
| Left empty | Gradient boosting can read gaps as they are |

## Tested on

Datasets with at least one input missing in 5% of rows: Diabetes, Underactive thyroid.

## Results

![Missing values](result.png)

- **Median and a flag**: better in 0, worse in 1, no clear difference in 3 of 4 comparisons.
- **Similar people**: better in 0, worse in 2, no clear difference in 2 of 4 comparisons.
- **Predicted**: better in 0, worse in 2, no clear difference in 2 of 4 comparisons.
- **Left empty**: better in 0, worse in 0, no clear difference in 2 of 2 comparisons.

### Logistic regression

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Diabetes | Median | 0.832 |  | 0.158 |  |
| Diabetes | Median and a flag | 0.833 | +0.001 (-0.006 to +0.008) | 0.157 | no clear difference |
| Diabetes | Similar people | 0.833 | +0.001 (-0.001 to +0.002) | 0.158 | no clear difference |
| Diabetes | Predicted | 0.833 | +0.001 (-0.001 to +0.002) | 0.158 | no clear difference |
| Underactive thyroid | Median | 0.980 |  | 0.029 |  |
| Underactive thyroid | Median and a flag | 0.978 | -0.002 (-0.004 to -0.000) | 0.029 | **worse** |
| Underactive thyroid | Similar people | 0.967 | -0.013 (-0.017 to -0.010) | 0.035 | **worse** |
| Underactive thyroid | Predicted | 0.969 | -0.011 (-0.014 to -0.008) | 0.035 | **worse** |

### Gradient boosting

| Dataset | Option | ROC AUC | Change | Brier |  |
|---|---|---|---|---|---|
| Diabetes | Median | 0.826 |  | 0.162 |  |
| Diabetes | Median and a flag | 0.829 | +0.002 (-0.000 to +0.004) | 0.160 | no clear difference |
| Diabetes | Similar people | 0.827 | +0.001 (-0.005 to +0.006) | 0.161 | no clear difference |
| Diabetes | Predicted | 0.828 | +0.002 (-0.004 to +0.007) | 0.160 | no clear difference |
| Diabetes | Left empty | 0.827 | +0.001 (-0.005 to +0.005) | 0.161 | no clear difference |
| Underactive thyroid | Median | 0.998 |  | 0.004 |  |
| Underactive thyroid | Median and a flag | 0.997 | -0.000 (-0.000 to +0.000) | 0.004 | no clear difference |
| Underactive thyroid | Similar people | 0.994 | -0.004 (-0.005 to -0.002) | 0.012 | **worse** |
| Underactive thyroid | Predicted | 0.993 | -0.004 (-0.006 to -0.002) | 0.016 | **worse** |
| Underactive thyroid | Left empty | 0.998 | +0.000 (-0.000 to +0.001) | 0.005 | no clear difference |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. A person never sits on both sides, and everything is learned inside the training part. Intervals come from resampling people 400 times. An option counts as better or worse only if its whole 95% interval is on one side of zero and the change is at least 0.002. With this many comparisons a few will look clear by luck.

```bash
cd ml && dvc repro topic@missing-values playbook-pages
```
