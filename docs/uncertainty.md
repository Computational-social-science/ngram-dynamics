# Edition sensitivity and simultaneous ranking

This development interface separates observed changes in archival data from uncertainty under a sampling model. All examples use a local installation of this checkout. The PyPI 0.2.1 quickstarts are separate.

The [language lab](language-lab.md) aligns the recorded years of all eight pairs and three Viewer editions. The [four-word English example](i18n/english.html) separates changes of the complete order from changes within each preselected pair.

## Compare verified snapshots

The first two commands contact Google Books. Use distinct output paths, one request at a time. The last command works offline.

```sh
usage-frequency fetch --profile --corpus en-US-2019 --term toward --term towards --start-year 1900 --end-year 2019 --output books-run-us-old
usage-frequency fetch --profile --corpus en-US --term toward --term towards --start-year 1900 --end-year 2022 --output books-run-us-new
ngram-audit compare books-run-us-old books-run-us-new --terms toward towards --split-year 1970 --endpoint 2008
```

```python
from ngram_dynamics import compare_editions

r = compare_editions("books-run-us-old", "books-run-us-new", terms=("toward", "towards"),
                     split_year=1970, endpoint=2008)
print(r["budget"], r["holdout"]["fraction_within"])
```

For all [eight languages and the additional English collections](multilingual-observations.md), the suffixes `-2012` and `-2019` request [explicit corpus labels](https://books.google.com/ngrams/info) for each target and the control. The archive records the exact expression, expected response label and unsmoothed values. These historical modes require a profile and literal single words. Restrict end years to 2008 and 2019 respectively. Requests outside coverage can return padded zeros. The current alias is a dated capture, so retain the archive and its digest. Match control, collection and literal labels, and use the common calendar.

Run `usage-frequency verify DIRECTORY --acquisition` to inspect capture times, cache use and control coverage. Comparison checks the response history of the selected terms. Full or partial reuse and unknown provenance suppress calibration while retaining descriptive observations. Different timestamps alone cannot establish independence.

For each jointly positive word-year with earlier and later fractions $x,y$, record $|y-x|/x$. With $m$ such cells strictly before the split year, take one-based order statistic $\lceil 0.95m\rceil$. The holdout fraction counts later positive cells within that fixed budget. The budget depends on direction. Missing observations, double zeros and one-sided zeros have separate counts. No usable training cells give a null budget. A budget at least one cannot be passed to the relative perturbation model. Same-release repeats may reflect upstream caching. Compare the request ledgers and original responses before describing two captures as independent.

Shared scale shifts can change both levels while preserving the ratio. The signed log-ratio shift is $\log(y_A/x_A)-\log(y_B/x_B)$. Compare both the word-level revisions and identity of the leading form. Count reversals only on shared consecutive resolved years within each period. An edition revision can combine changes in corpus composition, OCR, tokenization and normalization. There is no ground-truth error distribution or guaranteed out-of-sample coverage here.

## Simultaneous confidence sets for categorical counts

Install the optional dependency with `python -m pip install ".[inference]"` in the checkout. The bundled example contains invented counts.

```sh
ngram-audit infer examples/multinomial.csv --sampling iid_multinomial --alpha 0.05
```

```python
import csv
from ngram_dynamics import rank_confidence

with open("examples/multinomial.csv", encoding="utf8", newline="") as source:
    result = rank_confidence(csv.DictReader(source), sampling="iid_multinomial")
print(result["first_change_sets"])
```

Use a prespecified set of mutually exclusive categories on independent identically distributed trials within each year. An unlisted residual category is allowed. Each supplied year needs every candidate count, including measured zeros. Do not round Viewer fractions into counts or treat repeated words in one book as independent trials. Report the sampling unit and whether the sampling assumptions hold. Do not apply this model to the Brown or UD controls below.

For every directed pair, test $H_0:p_i\le p_j$ against a strictly larger probability. Conditional on $n=x_i+x_j$, the least favorable upper tail is $P(\mathrm{Binomial}(n,1/2)\ge x_i)$. With $n=0$ use one. [SciPy's binomial test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html) evaluates the tail numerically. Holm adjustment spans both directions and all supplied years in this call. No independence among tests is required. Separate calls do not form a single protected family. This implementation follows the conditional-test approach to [multinomial rank inference](https://arxiv.org/abs/2402.00192).

If $a_i$ competitors are certified above $i$ and $b_i$ below it, return the inclusive interval $[1+a_i,K-b_i]$. The leader set includes every candidate with $a_i=0$. With probability at least $1-\alpha$ under the stated assumptions, all these outer sets cover the corresponding true ranks, including all tie-consistent positions. The sets may be conservative.

Disjoint adjacent leader sets certify a change. Matching singletons certify stability. Otherwise the edge remains unresolved. Within each consecutive positive-total block, a first switch into year $t$ remains possible when a common earlier leader exists and can differ from some candidate at $t$. A constant leader remains possible if the intersection over the block is nonempty. This projects simultaneous sets to a set of possible first-change years, allowing tie-consistent selections. A missing year or zero total starts a gap. No causal timing or subannual claim follows.

## External controls and language review

Use `python scripts/check_external.py . --list-urls` to list the Brown archive and eight Universal Dependencies 2.16 test files. Place those inputs under the indicated filenames in a private data directory, then run `python scripts/check_external.py DATA_DIRECTORY`. No text is redistributed. Brown counts are literal, lowercase token matches after removing the final POS suffix. The [Brown manual](https://listings.lib.msu.edu/public-corpora/cd421/manuals/brown/INDEX.HTM) describes its sampling frame. The UD checks use [CoNLL-U](https://universaldependencies.org/format.html) integer-ID words, exact FORM and UPOS. Multiword headers and empty nodes are skipped. See each treebank's license and citation requirements before using the texts.

The [review sheet](language-review.csv) is a blank annotation task. For each language, two independent native readers should inspect source contexts, note segmentation, script, POS and meaning, then adjudicate disagreements. Use pending, comparable, restricted, or exclude. Record the evidence reference and agreed restriction. A zero count in a small test split leaves that form unverified. No personal details are needed. Marking a case complete requires real independent judgments.
