# The playbook

What makes a dataset difficult, what people usually do about it, and what that did on the datasets here.
The automatic trainer follows these answers.

| Topic | Question | Short answer |
|---|---|---|
| [Missing values](missing-values/README.md) | What should go in the gaps? | The median is hard to beat. |
| [Long tails](long-tails/README.md) | Should skewed values be reshaped? | It can help linear models. Trees do not care. |
| [Extreme values](extreme-values/README.md) | What should happen to outliers? | Never remove the people. Robust scaling suits linear models. |
| [Uneven groups](uneven-groups/README.md) | Does balancing the classes help? | Move the cut-off instead of balancing. |
| [Repeated information](repeated-information/README.md) | What if two inputs say the same? | It harms the explanation more than the prediction. |
| [Helpful ratios](helpful-ratios/README.md) | Do ratios that doctors use help the model? | No gain on any dataset here. |
| [Which algorithm](which-algorithm/README.md) | Is there one best algorithm? | There is no single best one. |
| [Few people](few-people/README.md) | How much data does a model need? | Below about 150 people, stay simple. |
| [Tuning](tuning/README.md) | Does searching for better settings pay off? | It promises more than it delivers. |
