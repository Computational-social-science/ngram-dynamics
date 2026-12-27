# What can a ranking establish?

For a worked comparison of all eight archived pairs, see [Comparing annual observations across eight languages](multilingual-observations.md).

The development build adds optional comparisons. The public 0.2.1 quickstarts and four-column CSV remain valid. In a fresh environment, install this checkout with `python -m pip install .`. The examples use only the standard library after installation.

## Start without a checkout after installing the development wheel

```python
from ngram_dynamics import analyze, example_records

report = analyze(example_records(), endpoint=2004, top_k=1, rank_evidence=True)
summary = report["groups"][0]["rank_evidence"]["positive_only"]["leader"]
assert summary["adjacent_changes"] == summary["comparable_adjacent_transitions"] == 1
```

## Start with the repository data

```sh
trd docs/observations.csv --endpoint 2022 --top-k 1 --compare-zeros --relative-error 0.01 --no-pairs
```

The strict report and SI measures retain their existing denominators. The separate `groups[i].rank_evidence` block uses adjacent calendar years, even when the SI report is sampled at another stride. Set `--rank-evidence` without `--relative-error` to omit the perturbation analysis.

| Question | Required observations | What changes |
|---|---|---|
| Full order | All candidates observed, all distinct | Any position in the complete list |
| Unique leader | All observed, a single maximum | Identity of the leader |
| Top-k membership | All observed, a strict gap at the cutoff if k is smaller than the panel | The set of members, independent of internal ordering |
| Oriented pair | Only the selected two need be observed and unequal | The higher of those two |

The first three are reported independently under `positive_only` and `include_returned_zero`. The former requires positive values throughout the panel. A missing value blocks the panel under both. A measured zero is an observation, without a claim that the underlying book count was zero. At k equal to panel size, complete membership is structurally constant. The list of members is sorted by name for serialization. It conveys no order within the set.

Counts use only consecutive, resolved calendar years. An empty denominator yields null. For each question, inspect `status_counts`, `resolved_years`, `comparable_adjacent_transitions`, `adjacent_changes` and `change_rate`. Compare policies over their shared years before interpreting different counts.

## Two comparisons from a single verified archive

The following live query sends the four terms and the control to Google Books. Skip it if you have a matching archive. Use a new directory for each corpus.

```sh
usage-frequency fetch --profile --corpus en-GB --term toward --term towards --term color --term colour --start-year 1900 --end-year 2022 --output books-run-gb
trd books-run-gb --viewer-terms toward towards --endpoint 2022 --rank-evidence --pair en-GB toward towards
```

```python
from ngram_dynamics import analyze_viewer

report = analyze_viewer(
    "books-run-gb", endpoint=2022, top_k=1, relative_error="0.01",
    terms={"direction": ["toward", "towards"], "spelling": ["color", "colour"]},
    pairs=[("direction", "toward", "towards"), ("spelling", "color", "colour")],
)
for group in report["groups"]:
    summary = group["rank_evidence"]["positive_only"]
    print(group["group"], summary["leader"], summary["leader_sensitivity"])
for pair in report["pairs"]:
    print(pair["first"], pair["second"], pair["rank_evidence"]["years"][-1])
```

A flat list of terms creates one group named after the corpus. A mapping creates separate candidate sets from one verified snapshot. The original form is the key. Missing channels stay missing. Selected pair triples preserve orientation and reject duplicates, including reversed duplicates. The default is all unordered pairs in sorted order. `pairs="none"` skips pair trajectories altogether, including their zero-comparison counts. This saves the $T n(n-1)/2$ pair-year records per group. It does not change the optional trend model or its hypothesis family.

For positive levels the pair fields `ratio` and `log_ratio` describe first divided by second and its natural logarithm. A positive tie has log ratio zero. A zero or missing level gives null. The annual `top_two` distance uses the leader divided by the next largest value. The identities can change between years. Use an oriented pair to follow a fixed contrast. Values are decimal strings rounded for display to 34 significant digits. Orders use the original decimals. No log floor affects a ranking.

Viewer fractions can have different denominators by n-gram order. Inspect the manifest digest, expression, returned label, control and corpus in `viewer_source`. A label's whitespace token count does not establish the corpus tokenizer's order. Treat cross-order ratios as ratios of published fractions. Four-column CSV users must supply the meaning and comparability of the scores.

## How robust is a change?

Assume each positive observed value $x$ can independently vary in $[x(1-d), x(1+d)]$, with $0\le d<1$. Zero stays zero. Missing data remain unknown. For $x>y>0$, the lead is guaranteed precisely when

$$x(1-d)>y(1+d) \iff d<\frac{x-y}{x+y}.$$

The right side is `break_even`. At equality a tie is possible but a strict reversal is impossible. This explains why an uncertain guarantee can coexist with a single possible strict winner. The implementation compares the interval endpoints directly. The error input allows at most 1,000 fractional digits.

Bounds condition on the originally resolved unique-leader years and a strict winner at each such year. Original ties at the top and unresolved years split the calendar. A challenger is feasible exactly when its upper endpoint exceeds the original leader's lower endpoint. A dynamic program retains the minimum and maximum accumulated changes ending with each feasible leader, adding one when the preceding leader differs. Independent annual perturbations make these bounds attainable. Shared systematic bias, sampling probabilities and confidence intervals require separate assumptions.

## Language and corpus

Use `language_profile("fr")` with `fetch(..., corpus="fr", profile=...)` or the CLI flag `--profile`. The supported corpus codes are en, en-US, en-GB, en-fiction, zh, fr, de, es, it, ru and iw. Hebrew uses language he and corpus iw. Profiles select a control, preserve case and accents, and retain every original input key. NFC is the default for profiled terms. Choose `--normalization none` to preserve code points. Only `--hyphens ascii` maps U+2010 and U+2011 to ASCII hyphens. Ambiguous label collisions fail before a request. French, English and Italian profiles accept internal apostrophes. Hebrew marks are retained. Sharp s and ss remain distinct. Use explicit terms for Chinese and other non-English profiles. A successful local validation does not guarantee a particular server tokenization or a returned series.

Unprofiled decimal exports retain the 1.0.2 format. Profiled exports use 1.1.0 and require the new verifier. The verifier also reads legacy 1.0.0 and 1.0.1 exports.

## Regression checks

Run `python scripts/check_guides.py` against the installed wheel. It exercises the eight quickstarts offline with synthetic fixtures. Use `--published 0.2.1` in a separate environment installed from PyPI. The optional `--snapshots` accepts the December 2026 validation kit's snapshots directory for independent replay of archived observations. The [measurement guide](ranking-mathematics.md) documents the source equations and the pinned Farranks comparisons. The additional observation rules above are project extensions.
