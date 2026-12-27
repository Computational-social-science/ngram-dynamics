# Ngram Dynamics · Annual frequencies and changes of leader

**English** · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

Does the same spelling lead in different collections of books? Ngram Dynamics compares annual frequencies, counts changes of leader and shows where a comparison is impossible. You can start with your own CSV and work entirely offline.

## Install from PyPI

Use Python 3.11 or later. In an empty directory, run `python -m venv .venv`. Activate it in PowerShell with `.\.venv\Scripts\Activate.ps1` or in macOS or Linux with `source .venv/bin/activate`.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

The release number is 0.2.1. The two command-line tools have separate version numbers. The default analysis uses the standard library. Install `python -m pip install "ngram-dynamics[trend]==0.2.1"` only for the optional trend model.

## Try a five-year example offline

Run this Python block once in the same directory. It creates a new UTF-8 CSV with **invented frequencies**. It refuses to overwrite an existing file. No repository checkout is needed.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("color", "colour")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-en.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

Expect `1 1`. Only 2000 and 2001 form a comparable pair, and the leader changes. A recorded zero in 2002 and a blank in 2003 interrupt the series. The 2004 observation starts a new run.

## Inspect the same data from the command line

```sh
trd demo-en.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` and `temporal-rank` are aliases. The JSON includes the original ranking and a separate comparison that counts a recorded zero below a positive value. A blank remains unknown. In this release `--top-k 1` selects the leader only after the full list can be ordered.

## How do four words change places in English books?

[Four ranks in 2000](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=en&corpus=en&start=1800&roster=all&mode=rank&year=2000) · [A pair reverses in 2020](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=en&corpus=en&start=1800&roster=direction&mode=frequency&year=2020) · [US books](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=en&corpus=en-US&start=1800&roster=direction&mode=frequency&year=2020) · [British books](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=en&corpus=en-GB&start=1800&roster=direction&mode=frequency&year=2020)

[Explore the four forms in pooled English first, then compare publication regions and start years ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/english.html?ui=en) · [Annual fractions, 1800–2022 (CSV)](data/english-four.csv) · [Rank studio ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=en&ui=en)

The next command submits two public strings and a positive control to Google Books. Use a fresh output directory. Verification reads the archive locally. Keep the manifest and raw responses together.

```sh
usage-frequency fetch --corpus en --control "the" --term "color" --term "colour" --start-year 1900 --end-year 2022 --output books-en
usage-frequency verify books-en
```

### Recalculate the result from the two verified term series

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-en")
verify(folder)
with (folder / "annual.csv").open(encoding="utf-8", newline="") as source:
    rows = [
        dict(group=r["corpus"], year=r["year"], variant=r["key"], frequency=r["fraction"])
        for r in csv.DictReader(source) if r["channel"] == "term"
    ]
report = analyze(rows, start_year=1900, endpoint=2022)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

The December 2026 snapshot returns `0 122`. From 1900 through 2022, *color* led in all 123 years of English and American English. In British English *colour* led every year. English fiction had 12 changes of leader. Repeat with `en-US`, `en-GB` or `en-fiction` and a distinct directory for each corpus. The composition of a collection matters.

## How much can change while the same form stays ahead?

Use *toward* / *towards* to compare the US and British English collections. Keep each ratio within a corpus. The example also retrieves *color* / *colour* as a second comparison. Leave at least 2.1 seconds between requests.

```python
import csv
import time
from decimal import Decimal
from math import exp, log
from pathlib import Path
from statistics import fmean
from ngram_dynamics import fetch, verify

for code in ("en-US", "en-GB"):
    if code == "en-GB":
        time.sleep(2.5)
    folder = Path("contrast-" + code)
    fetch(folder, terms=["toward", "towards", "color", "colour"],
          corpus=code, control="the", start_year=1900, end_year=2022)
    verify(folder)
    with (folder / "annual.csv").open(encoding="utf-8", newline="") as f:
        data = {(int(r["year"]), r["key"]): Decimal(r["fraction"])
                for r in csv.DictReader(f) if r["status"] == "positive"}
    for a, b in [("toward", "towards"), ("color", "colour")]:
        if any((year, term) not in data for year in range(1900, 2023) for term in (a, b)):
            raise ValueError("Incomplete positive series")
        ratios = [data[y, a] / data[y, b] for y in range(1900, 2023)]
        means = [exp(fmean(log(x) for x in block)) for block in (ratios[:10], ratios[-10:])]
        print(code, a, sum(x > 1 for x in ratios), *(round(v, 3) for v in means))
```

| Corpus | Annual ratio | Years the numerator led | 1900–1909 | 2013–2022 |
|---|---|---:|---:|---:|
| en-US | *toward* / *towards* | 123 | 2.717 | 3.725 |
| en-GB | *toward* / *towards* | 0 | 0.106 | 0.523 |
| en-US | *color* / *colour* | 123 | 18.913 | 9.721 |
| en-GB | *color* / *colour* | 0 | 0.036 | 0.680 |

The last two columns give the geometric mean of annual frequency ratios. In British English, *towards* led in all 123 years, yet the ratio of *toward* to *towards* grew by a factor of about 4.92 between the two decades. General English recorded seven changes of leader for this pair. Publication location does not establish author nationality or reader preference.

![Annual frequency ratios for two word pairs in US and British English books](media/english-ratios.svg)

## How to interpret the result

Each frequency has a denominator specific to its n-gram order. Keep corpus, time window, case and candidate set fixed when interpreting rank changes. A leader is the highest measured query among these candidates. The ranking alone cannot date a change in language use.

For a compound, `--family over+correction` generates several searches. The primary hyphen query `[over - correction]` and the alternative `[over-correction]` may differ. Keep their results separate. Use a new directory for this example.

```sh
usage-frequency fetch --family over+correction --start-year 2012 --end-year 2022 --output compound-en
usage-frequency verify compound-en
trd compound-en --viewer-family over+correction --endpoint 2022 --diagnostics
```

## Documentation and citation

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).
