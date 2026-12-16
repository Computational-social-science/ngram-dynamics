# Ngram Dynamics

[![Tests](https://github.com/Computational-social-science/ngram-dynamics/actions/workflows/ci.yml/badge.svg)](https://github.com/Computational-social-science/ngram-dynamics/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE)

Which spelling led in a particular year? When did the order reverse? **Ngram Dynamics** combines two Python tools that can also run independently.

| Tool | Input | Output |
| --- | --- | --- |
| [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) | Terms or spelling families | Annual Google Books relative frequencies, query metadata and verifiable responses |
| [Temporal Rank Dynamics (TRD)](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) | A verified export or your own CSV | Annual ranks, leader runs, reversals, rank changes and turnover |

The core package runs on Python 3.11 or later with the standard library. Its default analysis works offline on saved data. An optional `trend` extra adds numerical dependencies for model fitting.

## Install

Install the [versioned wheel](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.1.0) directly from GitHub.

```sh
python -m pip install https://github.com/Computational-social-science/ngram-dynamics/releases/download/v0.1.0/ngram_dynamics-0.1.0-py3-none-any.whl
```

Once the release appears on [PyPI](https://pypi.org/project/ngram-dynamics/), the equivalent command is `python -m pip install ngram-dynamics==0.1.0`. Use a fresh environment if you have installed standalone copies of `usage_frequency` or `temporal_rank`.

## See a reversal offline

```python
from ngram_dynamics import analyze

rows = [
    {"group": "example", "year": year, "variant": name, "frequency": value}
    for year, a, b in [(2000, "3e-6", "1e-6"), (2001, "2e-6", "4e-6")]
    for name, value in [("A", a), ("B", b)]
]
report = analyze(rows, endpoint=2001)
for year in report["groups"][0]["years"]:
    print(year["year"], year["ranks"][0]["variant"])
```

This prints `2000 A` and `2001 B`. The [longer example](https://github.com/Computational-social-science/ngram-dynamics/blob/main/examples/variants.csv) includes two reversals and a missing observation. From a source checkout, run `trd examples/variants.csv --endpoint 2004 --diagnostics`.

## Fetch, verify and rank a family

The following example sends public query strings to the Google Books Ngram Viewer. Use an empty output location. The default window spans 1800–2022 with smoothing set to zero.

```sh
usage-frequency fetch --family over+correction --output books-run
usage-frequency verify books-run
trd books-run --viewer-family over+correction --endpoint 2022 --diagnostics --compare-zeros --log-floor
```

The Python equivalent uses a separate directory.

```python
from ngram_dynamics import fetch, verify, analyze_viewer, diagnose

path = "books-run-python"
fetch(path, families=["over+correction"])
verify(path)
report = analyze_viewer(path, family="over+correction", endpoint=2022)
print(diagnose(report)["groups"][0]["leader_changes"])
```

- The primary hyphen query is `[over - correction]`. The alternate bracket query is kept separate. Different n-gram orders use different denominators. Comparisons describe the relative frequencies displayed by the Viewer.
- A returned zero, a missing observation and a positive value have distinct meanings. The default comparison requires unequal positive values. `--compare-zeros` adds a secondary ordering in which an observed zero falls below a positive fraction. Missing observations stay unordered.
- `--log-floor` reports half the smallest positive fraction in the available panel for the selected corpus, snapshot and years. A minimum of 10⁻¹² gives ε = 5 × 10⁻¹³. The optional log input leaves all positive values and raw data intact. With no positive observations, ε is undefined.
- The Viewer web endpoint can change. Keep the manifest and raw records with the study, check the [Viewer documentation](https://books.google.com/ngrams/info) and respect rate limits. For bulk work use [dated releases](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html). This project is independent of Google.

## Cite

Hu, Z. (2026). *Ngram Dynamics* (Version 0.1.0) [Computer software]. GitHub. https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.1.0

[Download BibTeX](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CITATION.bib) · [Citation File Format](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CITATION.cff)

For the empirical ranking measures, also cite Iñiguez, G., Pineda, C., Gershenson, C., & Barabási, A.-L. (2022). [Dynamics of ranking](https://doi.org/10.1038/s41467-022-29256-x). *Nature Communications, 13*, 1646. Record your corpus, query settings, time window and retrieval date separately. The treatment of gaps, zeros and finite logarithms is documented in the TRD manual.

## Development

[Contributing and release checks](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CONTRIBUTING.md) · [Changes](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CHANGELOG.md) · [MIT license](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE)
