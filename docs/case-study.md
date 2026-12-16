# When did the hyphen lose its lead?

[Explore the full calendar interactively](https://computational-social-science.github.io/ngram-dynamics/) · [Download annual fractions](observations.csv)

In the ten years shown below, the first two forms switched places three times. The spaced form stayed third. The dates refer to successive annual observations. Lines connect the observations and give no information about the order within a year.

![The 1960 order and the three lead changes from 1955 to 1964](media/ranks.png)

| Year | overcorrection | over-correction | over correction | Leader |
| --- | ---: | ---: | ---: | --- |
| 1958 | 22.44 | 19.35 | 2.68 | overcorrection |
| 1959 | 19.53 | 19.76 | 4.94 | over-correction |
| 1960 | 21.14 | 18.84 | 2.37 | overcorrection |

The table shows the [Google Books Ngram Viewer](https://books.google.com/ngrams/info) fraction for each query multiplied by 10⁹ and rounded to two decimals. Ranking uses the unrounded values in the [CSV](../examples/overcorrection.csv). The primary hyphen channel uses `[over - correction]`. Each query uses its own order's denominator. The three numbers therefore cannot be interpreted as shares of one spelling family.

## Compare the underlying curves

In the [explorer](https://computational-social-science.github.io/ngram-dynamics/), the upper panel shows all three unsmoothed annual Viewer fractions on a common plot. The lower panel shows their ranks. Both panels track the same year. Switching the list boundary or observed-zero rule changes only the rank calculation. The 1830 observation illustrates how a recorded zero can interrupt a rank trajectory.

For the full 1800–2022 record, the [downloadable CSV](observations.csv) and [browser data](observations.js) contain the same values. Run `python scripts/export_demo.py books-run` from a checkout with the original verified export to rebuild them. A changed source or incompatible calendar can fail the reference checks.

The [paired animation](media/compare.gif) records the browser view, year by year. To regenerate it, install Playwright and Pillow, run `python -m playwright install chromium` and then `python scripts/capture_explorer.py`.

## Reproduce the comparison

Use an installed copy of Ngram Dynamics and run the following from the repository root.

```python
import csv
from ngram_dynamics import analyze, diagnose

with open("examples/overcorrection.csv", encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))

for k in (3, 1):
    result = analyze(rows, endpoint=1964, top_k=k)
    group = result["groups"][0]
    switches = [t["to_year"] for t in group["transitions"] if t["positions"][0]["changed"]]
    print(k, switches, group["measures"]["flux"]["mean"])
```

| Visible ranks | Years with a new leader | Exits per transition divided by list size, averaged over nine transitions |
| --- | --- | ---: |
| Top three | 1957, 1959, 1960 | 0 |
| Top one | 1957, 1959, 1960 | 1/3 |

A fixed set of three forms guarantees zero membership flux when all are observed and displayed. Only rank 1 matters in a top-one list. In that case each leader change is also a membership change. The [test](../tests/test_case_study.py) checks both conclusions and the calendar.

## Source and scope

We selected 1955–1964 to illustrate reversals after inspecting the full history. This descriptive example cannot establish how often spelling conventions change in other words. In the original 1800–2022 export, 137 of 222 adjacent year pairs had complete positive, untied rankings at both ends. The leader changed in 17 of those 137 comparisons. Unresolved years break the series.

The public request used English (`en`), exact lowercase forms and smoothing 0. The response was retrieved on 16 December 2026 at 03:27:20 UTC. Its SHA-256 was `30b89ab22c2ac9c37cb5cc74477345754f70b321d864e540562a8661665682d9`. The [Viewer](https://books.google.com/ngrams/graph?content=overcorrection%2C%5Bover%20-%20correction%5D%2Cover%20correction&year_start=1955&year_end=1964&corpus=en&smoothing=0) can change. The exact example observations are included so that recalculation does not depend on a live request.

```sh
usage-frequency fetch --family over+correction --output books-run
usage-frequency verify books-run
trd books-run --viewer-family over+correction --start-year 1955 --endpoint 1964 --diagnostics
```

To rebuild the [animation](media/ranks.gif) from the frozen CSV, install Pillow in the development environment and run `python scripts/render_demo.py`. The [renderer](../scripts/render_demo.py) uses Segoe UI when available on Windows and otherwise DejaVu Sans. Use `--fonts` to point to the DejaVu font directory. The selected year advances in one-year steps with longer pauses at 1959 and 1960. The display timing has no statistical meaning.
