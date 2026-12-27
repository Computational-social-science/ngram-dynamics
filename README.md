# Ngram Dynamics

**English** · [简体中文](docs/i18n/README.zh-CN.md) · [Français](docs/i18n/README.fr.md) · [Deutsch](docs/i18n/README.de.md) · [Español](docs/i18n/README.es.md) · [Italiano](docs/i18n/README.it.md) · [Русский](docs/i18n/README.ru.md) · [עברית](docs/i18n/README.he.md)

[![PyPI](https://img.shields.io/pypi/v/ngram-dynamics.svg)](https://pypi.org/project/ngram-dynamics/)

[![Tests](https://github.com/Computational-social-science/ngram-dynamics/actions/workflows/ci.yml/badge.svg)](https://github.com/Computational-social-science/ngram-dynamics/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://github.com/Computational-social-science/ngram-dynamics/blob/main/pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE)

## Interactive case studies

Explore annual English Google Books frequencies from 1800 to 2022. Both cases run in the browser, with smoothing set to zero.

| Case | What to look for | Annual data |
| --- | --- | --- |
| [**01 · Spelling change**](https://computational-social-science.github.io/ngram-dynamics/) | When did *overcorrection* overtake *over-correction*? Follow three spellings through 223 years. | [669 observations](https://computational-social-science.github.io/ngram-dynamics/observations.csv) |
| [**02 · Frequency and rank**](https://computational-social-science.github.io/ngram-dynamics/case-rank.html) | How could *The* keep its rank while *on* and *not* traded places? Explore 45 selected word forms. | [10,035 observations](https://computational-social-science.github.io/ngram-dynamics/case-rank.csv) |

**[What can a steady rank hide?](https://computational-social-science.github.io/ngram-dynamics/case-rank.html?example=exchange)** In 1800, ranks 16–18 were *not*, *The*, *on*. In 1801 they were *on*, *The*, *not*. Of 9,990 year-to-year comparisons, 7,927 showed no change in rank. In **89** of those (1.12%), the set of forms above the tracked word changed.

Frequencies in this case refer to all English unigrams in each year. Ranks apply only to the selected set. [Compare *a* with *in*](https://computational-social-science.github.io/ngram-dynamics/case-rank.html?example=case) · [See why *are* fell two places](https://computational-social-science.github.io/ngram-dynamics/case-rank.html?example=move) · [Reproduce the counts](https://computational-social-science.github.io/ngram-dynamics/case-rank.html#methods)

**When did *overcorrection* overtake *over-correction*?** In this ten-year window, it happened twice. The closed spelling took the lead in 1957, lost it in 1959 and regained it in 1960.

**[Open the interactive explorer ↗](https://computational-social-science.github.io/ngram-dynamics/)** &nbsp; Follow 223 years of spelling changes in your browser. No installation required.

[![Unsmoothed Viewer frequencies above and the corresponding ranks below. The same cursor highlights three changes of leader between 1955 and 1964.](https://raw.githubusercontent.com/Computational-social-science/ngram-dynamics/main/docs/media/compare.gif)](https://computational-social-science.github.io/ngram-dynamics/)

[Static figure](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/media/compare.png) · [Rank animation](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/media/ranks.gif) · [30 annual observations](https://github.com/Computational-social-science/ngram-dynamics/blob/main/examples/overcorrection.csv) · [Reproduce the figure](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/case-study.md) · [Cite the software](#cite)

**Ngram Dynamics** turns Google Books time series into annual rankings you can inspect, reproduce and compare. Use it to study spelling conventions, follow competing terms, or supply your own frequency data.

## Three things to try in the [live demo](https://computational-social-science.github.io/ngram-dynamics/)

1. **Move from 1959 to 1960.** The unsmoothed annual curves above and the ranks below share one time axis. Move the cursor over either chart to compare the same year.
2. **Select Leader only.** Watch the same nine transitions produce a different membership flux as the list boundary changes.
3. **Go to 1830.** One spelling has a recorded zero. Toggle the zero rule to see what becomes rankable without changing any observation.

[Download all 669 observations](https://computational-social-science.github.io/ngram-dynamics/observations.csv) · [Inspect the method](https://computational-social-science.github.io/ngram-dynamics/#reproduce)

## Why track ranks?

A ten-year average hides all three reversals. Even a ranking that changes often can have stable membership. With all three forms visible, **zero** items enter or leave. With only the leader visible, **three of nine** transitions replace it. The list boundary changes the scientific question.

The figure uses annual English Viewer fractions scaled by 10⁹. Each n-gram order has its own denominator. These are descriptive results for this example. They do not establish when the language as a whole changed.

### Check the mathematics

The [ranking guide](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/ranking-mathematics.md) connects the paper, its supplement and the authors’ Farranks code. See why three spellings can yield top-half inertia of **0.25 or 0.875** on the same observations, and how to check a fitted rate on a small list. The [replication skill](https://github.com/Computational-social-science/ngram-dynamics/blob/main/.agents/skills/ranking-replication/SKILL.md) includes controls and the recorded English parameter discrepancy.

```python
from ngram_dynamics import finite_observables

pair = finite_observables(n0=2, n=2, tau=1, nu=0)
print(pair["mean_flux"])                      # 0.0
print(pair["by_rank"][0]["position_change"])  # 0.5
```

This example predicts what a two-slot model would do under specified probabilities. The annual ranks above come directly from the observations.

## Two tools, one installation

| Tool | Input | Output |
| --- | --- | --- |
| [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) | Terms or spelling families | Annual Google Books relative frequencies, query metadata and verifiable responses |
| [Temporal Rank Dynamics (TRD)](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) | A verified export or your own CSV | Annual ranks, leader runs, reversals, rank changes and turnover |

The core package runs on Python 3.11 or later with the standard library. Its default analysis works offline on saved data. An optional `trend` extra adds numerical dependencies for model fitting.

## Install

Install from [PyPI](https://pypi.org/project/ngram-dynamics/) with Python 3.11 or later.

```sh
python -m pip install ngram-dynamics
```

To reproduce this release, pin `ngram-dynamics==0.2.1`. The [GitHub release](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1) includes the same wheel and source archive with SHA-256 checksums. Use a fresh environment if you have installed standalone copies of `usage_frequency` or `temporal_rank`.

## Replay the case offline

From a checkout, compare the full ranking with the leader alone. Both commands use the same saved annual fractions and print JSON.

```sh
trd examples/overcorrection.csv --endpoint 1964 --diagnostics
trd examples/overcorrection.csv --endpoint 1964 --top-k 1 --diagnostics
```

## Try it in Python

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

## Research applications

| Question | What to inspect |
| --- | --- |
| Did the same form lead throughout the window? | Read annual ranks and unbroken leader runs. Check for missing years before counting switches. |
| Are the same items moving, or are new items entering? | Compare rank changes and displacement with flux and turnover. State the list boundary. |
| How much does a rare spelling affect the result? | Inspect coverage, then compare positive-only ordering with the separate observed-zero analysis. |

## Cite

Hu, Z. (2026). *Ngram Dynamics* (Version 0.2.1) [Computer software]. GitHub. https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1

[Download BibTeX](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CITATION.bib) · [Citation File Format](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CITATION.cff)

For the empirical ranking measures, also cite Iñiguez, G., Pineda, C., Gershenson, C., & Barabási, A.-L. (2022). [Dynamics of ranking](https://doi.org/10.1038/s41467-022-29256-x). *Nature Communications, 13*, 1646. Record your corpus, query settings, time window and retrieval date separately. The treatment of gaps, zeros and finite logarithms is documented in the TRD manual.

## Development

[Contributing and release checks](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CONTRIBUTING.md) · [Changes](https://github.com/Computational-social-science/ngram-dynamics/blob/main/CHANGELOG.md) · [MIT license](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE)
