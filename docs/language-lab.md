# What changes when a word takes the lead?

[Rank four seasons across eight collections](i18n/seasons.html) · [Open the eight-language lab](i18n/lab.html) · [Compare the four English words](i18n/english.html) · [Read the review protocol](language-review.md)

A word can rise without overtaking another word. A four-word ranking can also change while both pairs retain their internal order. Choose the corpus, the forms and the years before interpreting a reversal. All results below describe observed book frequencies. The counts of years are descriptive. They do not measure independent replications, statistical significance, author nationality or reader preference.

## A three-step reading path

1. **Start with the pooled English ranking in 2000.** [Open all four words at 2000](i18n/english.html?corpus=en&start=1800&roster=all&mode=rank&year=2000) and inspect the 1999 to 2000 transition, when *towards* passes *color* while both focal pairs keep their internal order.
2. **Follow a single pair.** In [pooled English in 2020](i18n/english.html?corpus=en&start=1800&roster=direction&mode=frequency&year=2020), *towards* overtakes *toward*. Advance one year to see the lead reverse again. For a second example, [inspect the spelling pair in 1885](i18n/english.html?corpus=en&start=1800&roster=spelling&mode=frequency&year=1885).
3. **Hold the pair and year fixed.** Compare *toward* and *towards* in [US books](i18n/english.html?corpus=en-US&start=1800&roster=direction&mode=frequency&year=2020) and [books published in Great Britain](i18n/english.html?corpus=en-GB&start=1800&roster=direction&mode=frequency&year=2020). Neither collection changes leader in 2020.

To examine edition differences separately, [compare *color* and *colour* over 1900–2008](i18n/lab.html?lang=en&edition=current&scope=three&mode=rank&from=1900&to=2008&year=2008), the years covered by all three English Viewer series.

## Why pooled English and regional series differ

In the [pooled English query](https://books.google.com/ngrams/graph?content=toward%2Ctowards%2Ccolor%2Ccolour&year_start=1800&year_end=2022&corpus=en&smoothing=0), compare the annual frequency of *toward* with *towards* and of *color* with *colour*. Use the four literal, lower-case words, with smoothing set to zero. The [complete annual fractions](i18n/data/english-four.csv) include all three collections. The [capture record](i18n/english-four.js) retains the query, extra control *the*, retrieval time and digests. The 1,476 values shared with the earlier 1900–2022 captures match exactly. This is an archive consistency check.

On 27 December 2026 the public graph for pooled English returned the same 892 frequency strings without the control term. We matched the `ngrams-data` JSON in the linked graph to the CSV by literal term and year. Its SHA-256 was `e8c3a9c64ef81c003326c2ae5c17bac72d89a881c1b036f6a8a19d68bfc4bbd8` for the JSON text alone. This checks the same data through two query paths. Count changes from annual observations, since the visible curves can pass between them.

| Collection | Years | Adjacent pairs | *toward* vs *towards* | *color* vs *colour* | Any rank change | Overall leader change |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| English | 1800–2022 | 222 | 7 | 5 | 51 | 16 |
| US | 1800–2022 | 222 | 5 | 9 | 48 | 22 |
| Great Britain | 1800–2022 | 222 | 0 | 0 | 11 | 10 |
| English | 1900–2022 | 122 | 7 | 0 | 29 | 16 |
| US | 1900–2022 | 122 | 0 | 0 | 15 | 15 |
| Great Britain | 1900–2022 | 122 | 0 | 0 | 9 | 8 |

The final four columns count transitions. The first two use only the named pair. A change in the complete order counts once even if several of the six possible pairwise comparisons reverse. The last column counts changes of the first-ranked word among all four. No ties or missing years occur in these four-word windows. A year of reversal is the later year.

In pooled English, 12 of the 51 changes in the full ranking include a reversal within at least one of the two named pairs. In the remaining 39 transitions, only words from different pairs change places. For example, [from 1999 to 2000](i18n/english.html?corpus=en&start=1800&roster=all&mode=rank&year=2000), *towards* passes *color* to take second place. Both stay below *toward* and above *colour*. To reproduce the split, take the union of the two lists of within-pair change years and intersect it with the list of years when the full ranking changes.

In pooled English, *color* and *colour* exchange ranks in 1879, 1881, 1883, 1884 and 1885. Starting in 1900 removes all five changes. The other pair switches in 1907, 1908, 1909, 1910, 1912, 2020 and 2021. In the regional 1900–2022 comparison, 123 years ahead and zero years ahead each mean zero reversals within the pair.

For a question about pooled English, use the pooled collection. The regional comparison asks whether the same pattern appears within each place of publication. In 2019–2020 the frequency ratio *toward* / *towards* falls from 1.113 to 0.812 in pooled English. It rises from 3.414 to 3.593 in US books and from 0.471 to 0.494 in books published in Great Britain. [Google defines English](https://books.google.com/ngrams/info) across publication countries. These two regional series cannot supply all publication weights. A change in composition is one possible explanation. The series alone cannot identify its contribution.

## Can two regions reproduce the pooled series?

In the [annual table](i18n/data/english-four.csv) each of the four pooled values lies between its two regional values in 2019, 2020 and 2021. This prompted an exploratory follow-up. Can the same US and British weights reproduce both *toward* and *towards* within a year?

Let P, U and B denote pooled, US and British frequencies per million, and let a and b denote *toward* and *towards*. A common linear mixture requires (Pₐ − Bₐ)(Uᵦ − Bᵦ) = (Pᵦ − Bᵦ)(Uₐ − Bₐ). This follows by eliminating the common weight. [Algebraic check](proofs/language-lab/SeasonRanks.lean)

| Year | Left product | Right product |
| --- | ---: | ---: |
| 2019 | −7,018.57 | −4,749.76 |
| 2020 | −5,404.00 | −1,745.50 |
| 2021 | −6,211.40 | −5,358.06 |

The products, in squared per-million units, differ in all three years. The intervals remain separate when each recorded frequency is perturbed by up to 0.001 per million in either direction. This is a numerical sensitivity check with an illustrative tolerance. It supplies no sampling error estimate. The failure precedes and follows 2020, so it cannot by itself explain the reversal. [Google’s pooled collection](https://books.google.com/ngrams/info) includes other publication regions. Their weights and the contributions of book selection and usage remain unknown.

## Compare only supported transitions

The [Viewer projection](i18n/lab-data.js) contains 1,976 paired annual rows from eight corpora across three editions. The English collection uses *color* and *colour*. French, German, Spanish and pooled English start in 1900. Chinese, Italian, Russian and Hebrew start in 1970. Window limits are inclusive. The interface language and the corpus selector are independent. Hebrew uses the interface tag `he` and the corpus code `iw`. Historical labels follow the [Viewer edition syntax](https://books.google.com/ngrams/info). “Current” refers to the recorded December 2026 responses.

| Selected series | Shared years | Possible transitions | Eligible transitions |
| --- | --- | ---: | ---: |
| Eight current Viewer series | 1970–2022 | 52 | 52 |
| Eight Viewer 2019 series | 1970–2019 | 49 | 37 |
| Eight Viewer 2012 series | 1970–2008 | 38 | 38 |
| All 24 Viewer series | 1970–2008 | 38 | 34 |
| Eight v3 count series | 1970–2019 | 49 | 37 |

An annual leader requires two observed, positive and unequal values. Each transition requires leaders at both consecutive years in every selected series. A gap excludes both adjacent transitions, if present. A change requires different leaders on an eligible transition. When no transition is eligible the count and rate are undefined. The [Lean statements](proofs/language-lab/SharedEdges.lean) cover these boundaries and the effect of adding a series. They establish properties of the comparison rules. They cannot validate a data source.

For the 2019 Viewer label, Chinese returns a zero for one form in 1970–1973. The Hebrew series has at least one zero in 2011, 2013, 2016, 2018 and 2019. Nine affected years therefore remove twelve transitions in the eight-series calendar. Only the four Chinese years fall in the 24-series overlap.

The main chart shows the selected pair. The shaded years, strips, changes and durations use the selected comparison calendar. A run counts the change year as year one. Five uninterrupted observations after and including a change qualify as five years ahead. A reversal can end a run earlier. A gap or the window boundary can instead leave follow-up incomplete. A run already present at the left boundary has no observed onset. In current Chinese, *电脑* first takes the lead in 2013 and holds it for four years. Its lead starting in 2020 has three observed years through 2022.

The CSV export retains the exact recorded fraction strings or integer counts. It distinguishes the focal pair's own leader from failures elsewhere in the selected calendar. The first row and unobserved comparisons leave the change field blank. Rounded graphic labels never determine the ranking.

## What the denominator check establishes

The [versioned one-gram projection](i18n/lab-counts.js) has 680 paired years from release `20200217`. Each [source manifest](i18n/counts/en.json) identifies an official shard and its annual totals, with generation, size, URL, provider checksum and SHA-256. Other manifests use the corpus code in place of `en`. Both literal keys were found in the same one-gram release for every corpus. Each available pair uses its corpus's annual one-gram total. Comparisons never pool raw counts across languages. Frequency per million is one million times the match count divided by that year's total.

Of 1,360 possible term-year cells, 1,350 contain a positive count. Four Chinese and six Hebrew counts are absent. Each corresponds to a Viewer 2019 zero. The raw projection preserves missing counts as unknown. The two sources have the same leader in all 671 paired years where both identify a leader. This agreement concerns order only. The [downloadable edition](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html) and the 2019 Viewer label share provenance. They are not independent samples. A Viewer response alone leaves the count denominator unverified.

Google Books Ngram data are attributed to Google under the [licence in the official index](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html). The displayed subsets, ranking summaries and graphics are derived here.

## Linguistic review

The [test aggregates](i18n/review-data.js) refer to pinned Universal Dependencies v2.16 test splits. An exact word uses an integer syntactic word ID in [CoNLL-U](https://universaldependencies.org/format.html). Surface ranges, joined words and embedded strings are tracked separately. The nine review cases cover eight main pairs and an extra US direction pair. All require independent reader decisions.

The [supplementary aggregates](i18n/supplement-data.js) keep every [registered split](language-supplements.json) separate. They are targeted reading aids. [Chinese GSDSimp](https://github.com/UniversalDependencies/UD_Chinese-GSDSimp/tree/r2.16) derives from traditional GSD. The supplementary material has six split matches of *计算机* and no single syntactic-word match. French has examples of both *clé* and *clef*, with sense still to be judged. The Hebrew samples lack an exact match for *טלויזיה*. No private sentences, reader identities or completed judgments are distributed. Consult the release repository linked for each sample for authorship and licence terms.

## Replay from the repository

Use an installation of this checkout, Python 3.11 or later and Node.js 22 or later. The first commands need no raw data or network.

```sh
python scripts/build_language_lab.py --check
python scripts/build_lab_counts.py --check
python scripts/build_english_example.py --check
python scripts/review_evidence.py --check
node --test tests/language_lab.test.cjs tests/english_example.test.cjs
```

These checks validate public projections, pins and fixtures. Full replay additionally needs the matching private raw captures. The two older English Viewer editions have archive-internal provenance and a pinned public projection. The earlier seven-language [edition record](edition-checks.json) does not supply independent English digests.

```sh
python scripts/build_language_lab.py --check --archives BOOKS_RUN
python scripts/build_english_example.py --check --archives BOOKS_RUN
python scripts/build_lab_counts.py --check --archives V3_DIR
python scripts/review_evidence.py --check --archives PRIVATE_UD_DIR --supplements SUPPLEMENT_DIR
```

The Viewer builders define the capture directories below `BOOKS_RUN`. For each v3 manifest, put its exact copy named `manifest.json`, the compressed shard and `totalcounts-1` in `V3_DIR/<provider tag>/`. Keep the exact provider index HTML named `V3_DIR/<provider tag>.html` beside the tag directories. Each manifest records its `index_url` and `index_sha256`. The tags are `eng`, `chi_sim`, `fre`, `ger`, `spa`, `ita`, `rus` and `heb`. A different provider response constitutes a new capture. Record the change before updating any projection or digest.
