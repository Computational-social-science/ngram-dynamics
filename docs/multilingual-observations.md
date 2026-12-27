# Comparing annual observations across eight languages

[Open the language lab](i18n/lab.html) · [Compare pooled and regional English](i18n/english.html) · [Check the shared calendars, count denominators and review status](language-lab.md)

When does a change of leader have a usable denominator? Three questions matter. Which forms were eligible, which consecutive years can be compared, and what population does each observed value describe?

Run the examples from this checkout after `python -m pip install .` in a fresh Python 3.11+ environment. These tools belong to the development version. The eight [reading guides](https://computational-social-science.github.io/ngram-dynamics/i18n/) retain the published 0.2.1 quickstarts.

## Replay a pair without network access

```sh
trd docs/i18n/data/pair-zh-CN.csv --sources docs/i18n/data/sources.json --endpoint 2022 --diagnostics --common-support leader
trd docs/i18n/data/pair-fr.csv --roster examples/guide-fr.json --sources docs/i18n/data/sources.json --endpoint 2022
turning-years docs/i18n/data/pair-zh-CN.csv --start-year 1970 --endpoint 2022
```

In the Chinese example the leading form changes in 2013, 2017 and 2020. The 2013 lead of *电脑* lasts four years. The 2020 lead has three observed years through 2022, so a five-year takeover remains right-censored. The [annual values](i18n/data/pair-zh-CN.csv) describe these two literal queries.

Each [source record](i18n/data/sources.json) identifies one case-sensitive, unsmoothed request. The reader checks the file digest, candidate labels, corpus, control, calendar and complete annual grid. Pass `--sources-sha256` with an independently retained digest to pin the record itself. This revision uses `9ec72d9db88f8f6f3c50367a5e943dabb1a2142b9f53854b0f8e19818bc8c482`. The CSV files contain fractions. Raw responses and corpus totals are absent. A successful check leaves `raw_response_verified` and `common_count_denominator_verified` false.

## Match the calendar before counting changes

```python
import json
from pathlib import Path
from ngram_dynamics import analyze_csv, common_support

data = Path("docs/i18n/data")
sources = data / "sources.json"
cases = json.loads(sources.read_text(encoding="utf-8"))["cases"]
reports = [
    analyze_csv(data / case["csv"], sources=sources, endpoint=case["year_end"])
    for case in cases
]
shared = common_support(*reports)
assert shared["calendar"] == [1970, 2022] and len(shared["edges"]) == 52
for group in shared["groups"]:
    print(group["group"], group["changes"], group["comparable_annual_transitions"])
```

English, French, German and Spanish start in 1900. The other four series start in 1970. All end in 2022. The intersection has 53 years and 52 adjacent transitions. Each group retains its own `available_edges`. A missing year breaks both neighbouring transitions. Without a shared transition, `changes` is null. Distinct group names keep the reports identifiable.

The default `full_order` requires the entire declared set to have a strict, positive ranking at both endpoints. For comparisons with lower-rank ties, request `rank_evidence=True` in each analysis and use `common_support(*reports, scope="leader")` for uniquely resolved positive leaders. The common calendar does not establish comparable senses, tokenization, corpus composition or independent samples.

## Declare identities before reading data

Use a group-to-list mapping, or include a relation as in [the French roster](../examples/guide-fr.json). The relation records the analyst's proposed comparison. A declared but unobserved form remains in the group. Undeclared rows, duplicate cells and ambiguous NFC identities fail validation. CSV and count rosters keep exact source spellings. Select `--normalization none` only when different code-point sequences are intentionally separate. NFC preserves case and accents. It leaves *Straße* and *Strasse* distinct.

A verified Viewer archive can resolve a canonically equivalent spelling under its saved normalization policy. Inspect `viewer_source` for the mapping to the archived keys. Supply `--viewer-roster` with a verified archive or `--roster` with CSV or pinned count inputs. For new English family requests with an NFC profile, every derived label must remain in NFC after the components are joined. Use explicit literal terms when a join changes the spelling. The [review table](language-review.csv) separates each pair's linguistic question from the software checks. Reader judgements are pending.

## Align counts without filling gaps

```sh
usage-frequency align --input examples/guide-fr-counts.csv --roster examples/guide-fr.json --start-year 2000 --end-year 2001 --output-csv aligned.csv
```

The [invented example](../examples/guide-fr-counts.csv) contains 7 and 3 matches in 2000. In 2001 one count is explicitly zero and the other is absent. The aligned file retains both states. It separates source, corpus, release and group. Only after checking that counts are compatible and mutually exclusive may you add `--assume-compatible-exclusive-counts`. This yields exact within-group fractions 7/10 and 3/10 in 2000. The 2001 shares remain undefined. A within-group total does not establish the size of the corpus.

For a local Google Books v3 snapshot use `trd MANIFEST --v3 --corpus CORPUS --release RELEASE --roster ROSTER --start-year FIRST --endpoint LAST --require-common-denominator`. Supply a JSON array of shard entries with `order`, `file`, `sha256`, `total_file` and `total_sha256`. Keep one release and one totals file per order. See [the executable fixture](../tests/test_pinned_rank_counts.py) for the compact file format and near ties. Exact count evidence remains in `count_source`.

| Group status | What the supplied data establish |
| --- | --- |
| `verified` | All required literal keys resolve to one order with annual totals in this pinned snapshot. |
| `mismatch` | Resolved keys use different orders. Their counts have different exposure definitions. |
| `unknown` | Required evidence is absent, including the case of Viewer fractions alone. |

The strict switch rejects both `unknown` and `mismatch`. Verification applies within each group. It cannot establish that occurrences are disjoint or that books were sampled independently.

## Check editions and repeated requests

Use `--profile` with corpus codes `en`, `zh`, `fr`, `de`, `es`, `it`, `ru` or `iw`. The Hebrew language code is `he` and its corpus code is `iw`. The English collections `en-US`, `en-GB` and `en-fiction` are also available. Append `-2012` or `-2019` to request a [specific Google Books edition](https://books.google.com/ngrams/info). This interface limits the final year to 2008 or 2019, respectively. Historical requests use literal single words and an edition-specific control.

On 27 December 2026, we checked the seven non-English pairs against both historical editions. All 14 responses returned the requested labels and a positive control throughout the requested window. The 2,086 annual term values in the resulting ledgers matched the locally archived responses. The [request and digest record](edition-checks.json) gives the exact windows and capture times. Rechecking those values requires the original response bytes, which are excluded from the repository. These checks concern retrieval only. They do not validate linguistic equivalence or the independence of editions.

```sh
usage-frequency fetch --profile --corpus fr-2019 --term clé --term clef --start-year 1900 --end-year 2019 --output books-run-fr-2019
usage-frequency verify books-run-fr-2019 --acquisition
trd books-run-fr-2019 --viewer-roster examples/guide-fr.json --endpoint 2019 --strict-capture-hours 24
```

Only the first command contacts Google Books. The 24-hour limit illustrates a user-selected tolerance. The strict check also requires uniform cache use and positive control values throughout the requested window. Review timestamps and source digests before [comparing editions](uncertainty.md). Replaying all or part of the selected responses, or lacking their provenance, withholds calibration. Descriptive rows remain available. Separate downloads alone cannot establish statistical independence.

Given a second archive for the same terms and control in the 2012 edition, run `ngram-audit date-support books-run-fr-2012 books-run-fr-2019 --terms clé clef --start-year 1900 --endpoint 2008`. This checks whether both editions resolve the start of the final lead on the shared calendar. An uninterrupted lead since the first year leaves the onset left-censored.

For package checks, run `python scripts/check_guides.py` after installing the wheel. For an independent replay of annual values and regression checks, run `python -m pytest tests/test_guide_observations.py` with the test dependencies installed.
