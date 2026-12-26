# Few people

**How much data does a model need?**

A flexible model can memorise a small dataset. A simple one cannot, so it often wins until there is enough data. Here models learn from smaller and smaller random parts of the training people and are scored on the same unseen ones.

## What we learned

- With 40 people gradient boosting came last on 4 of 5 datasets. For thyroid it was no better than a coin.
- It caught up only after a few hundred people.
- For liver disease, hepatitis C and thyroid, logistic regression was still improving at full size. More data would help there.

**In the trainer:** With fewer than 50 people in the smaller group, use only logistic regression and random forest, with a very small search.

## Tested on

Datasets with at least 500 people: Diabetes, Breast cancer cells, Liver disease, Hepatitis C, Underactive thyroid.

## Results

![Few people](result.png)

### Diabetes

| ROC AUC after learning from | 40 people | 80 people | 160 people | 320 people | 614 people |
|---|---|---|---|---|---|
| logistic regression | 0.783 | 0.800 | 0.820 | 0.831 | 0.832 |
| random forest | 0.786 | 0.794 | 0.812 | 0.827 | 0.832 |
| gradient boosting | 0.724 | 0.771 | 0.793 | 0.816 | 0.827 |

### Breast cancer cells

| ROC AUC after learning from | 40 people | 80 people | 160 people | 320 people | 455 people |
|---|---|---|---|---|---|
| logistic regression | 0.983 | 0.988 | 0.990 | 0.993 | 0.994 |
| random forest | 0.979 | 0.984 | 0.988 | 0.991 | 0.993 |
| gradient boosting | 0.957 | 0.971 | 0.983 | 0.990 | 0.992 |

### Liver disease

| ROC AUC after learning from | 40 people | 80 people | 160 people | 320 people | 456 people |
|---|---|---|---|---|---|
| logistic regression | 0.661 | 0.724 | 0.728 | 0.744 | 0.751 |
| random forest | 0.696 | 0.716 | 0.714 | 0.721 | 0.727 |
| gradient boosting | 0.672 | 0.678 | 0.699 | 0.714 | 0.722 |

### Hepatitis C

| ROC AUC after learning from | 40 people | 80 people | 160 people | 320 people | 486 people |
|---|---|---|---|---|---|
| logistic regression | 0.897 | 0.918 | 0.944 | 0.963 | 0.971 |
| random forest | 0.947 | 0.971 | 0.980 | 0.979 | 0.981 |
| gradient boosting | 0.841 | 0.955 | 0.976 | 0.981 | 0.990 |

### Underactive thyroid

| ROC AUC after learning from | 40 people | 80 people | 160 people | 320 people | 640 people | 1280 people | 2560 people | 2948 people |
|---|---|---|---|---|---|---|---|---|
| logistic regression | 0.903 | 0.930 | 0.938 | 0.931 | 0.950 | 0.970 | 0.977 | 0.980 |
| random forest | 0.946 | 0.985 | 0.989 | 0.994 | 0.996 | 0.997 | 0.999 | 0.999 |
| gradient boosting | 0.498 | 0.905 | 0.981 | 0.992 | 0.993 | 0.995 | 0.997 | 0.998 |

## How it was measured

5-fold cross-validation, repeated 3 times with other splits. The scored people are never learned from.

```bash
cd ml && dvc repro topic@few-people playbook-pages
```
