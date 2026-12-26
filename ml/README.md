# How the models are made

What a notebook does by hand, this folder does as a repeatable pipeline. Changing the data, the code or a setting rebuilds
only what depends on it.

| In a notebook | Here | Kept in |
|---|---|---|
| Load the CSV | `ingest`: download, compare the checksum, map to the app's inputs | `data/` (DVC) |
| `df.isna().sum()`, `df.describe()` | `ingest` stops on broken data; `explore` measures the rest | `reports/<condition>/data/eda.json` |
| Plots, hypothesis tests | `explore`: distributions, tests corrected for their number, overlap between inputs | `reports/<condition>/data/` |
| "I noticed X, so I did Y" | written down by a person | `decisions.yaml` |
| "It is skewed, so take the log" | the playbook: rules backed by an experiment per topic | `playbook.py`, `reports/playbook/` |
| Feature engineering | code shared with the API, so both compute the same | `backend/app/detectors/derived.py`, `preparation.py` |
| Try models, tune, keep the best | `train`: a search inside nested cross-validation | `models/` (DVC), every run in MLflow |
| Print the accuracy | `report`: all measures, with intervals and charts | `reports/<condition>/README.md`, `metrics/` |
| "Good enough" | `promote`: limits set before seeing results | `params.yaml`, `Artifacts/registry` |

**Start with the [model reports](reports/README.md).** Each covers one model from its data to its limits.

## The automatic trainer

Nothing is chosen by hand for a single condition. Every dataset goes through the same steps:

1. **Look.** Measure size, gaps, long tails, extreme values, uneven groups and repeated information.
2. **Plan.** Rules turn that into things worth trying. They never pick the winner, and the plain version always competes.
3. **Search.** Five algorithms with standard and random settings. The smaller the dataset, the smaller the search.
4. **Compare.** The result must clearly beat a simple model on people neither has seen. If not, the simple model is served.

The rules come from **[the playbook](reports/playbook/README.md)**: nine experiments, one per topic, that compare the usual advice on
the datasets here. The playbook and the models use the same datasets, so the rules may suit these better than new ones. The
comparison in step 4 protects each model from that.

## Rules that keep the results honest

- **Hypothesis tests describe the data; they do not pick the inputs.** Picking on all people and then testing on some of the same
  people leaks the answer. Anything learned from data (filling gaps, scaling, choosing inputs) happens inside the training folds.
- **Extra effort must earn its place.** Each model is built twice, simply and with the playbook. The playbook's is served only if it
  clearly does better on unseen people.
- **One person, one side.** Repeated recordings, slices of a scan and near-copies of an image never sit in both training and test.
- **Limits come first.** Gates are written before a model is tested, and are not loosened when it fails. Failures get a report too.
- **The test is used once.** Cut-offs are set on validation data and are not changed after seeing the test.

## Commands

```bash
dvc repro                                    # everything that is out of date
dvc repro report@diabetes                    # one model, with its data report
python -m openhealth_ml.report index         # the overview table
dvc repro topic@long-tails playbook-pages    # one playbook experiment and its page
python -m openhealth_ml.promote diabetes     # serve it, if it passes its gates
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

## Adding a condition

1. Describe its inputs in `backend/app/detectors/catalog.py` and its guidance in `backend/app/insights/knowledge_base.py`.
2. Add the source, its checksum and a parser to `openhealth_ml/datasets.py` (or `images.py`), and its name to `dvc.yaml`.
3. Run `dvc repro explore@<condition>`, read the result, and write what you decide in `decisions.yaml`.
4. Run `dvc repro report@<condition>`, then `promote`.

The report order follows [model cards](https://huggingface.co/docs/hub/model-card-annotated) and covers topics from
[TRIPOD+AI](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11019967/), the reporting guideline for clinical prediction models.
It is not a complete TRIPOD+AI report: no model here has been tested on people from a second hospital.
