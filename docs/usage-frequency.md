# Usage frequency

The [multilingual examples](multilingual-observations.md) show how to declare candidates, check historical captures and align counts for two or more forms.

`usage-frequency` retrieves annual observations from the Google Books Ngram Viewer and verifies saved runs. The `ngram-dynamics` distribution provides this command and the `usage_frequency` Python package. It requires Python 3.11 or later.

## Install

```powershell
python -m pip install ngram-dynamics==0.2.1
usage-frequency --help
```

The project is hosted at [Computational-social-science/ngram-dynamics](https://github.com/Computational-social-science/ngram-dynamics). The same distribution includes the `temporal-rank` and `trd` commands. Install the optional trend dependencies with `python -m pip install "ngram-dynamics[trend]==0.2.1"` when using trend analysis.

## Retrieve and verify

Usage Frequency 1.0.2 writes decimal fractions and identifies their encoding in the manifest. A positive response stays positive even below the range of a binary float. Two distinct decimal fractions retain their order. The display rate scales each fraction by one billion. Descriptive means use 34-digit decimal arithmetic. The verifier replays earlier 1.0.0 and 1.0.1 tables using their original float encoding.

Each new response must pass label, length, numeric range and positive-control checks before it can replace the cached entry for that URL. A failed refresh preserves the previous valid response. Cache entries are independent across URLs. Keep the exported run and its manifest for a reproducible analysis.

```powershell
usage-frequency fetch --family over+correction --family film+maker --output books-run
usage-frequency verify books-run
usage-frequency fetch --family over+correction --family film+maker --offline --output books-replay
usage-frequency fetch --term "[over - correction]" --output processed
usage-frequency fetch --input families.csv --output book-panel
```

An input CSV has one unique `family_id` column or a `term` column. A plain text input has one term per line. Other CSV columns remain local. Only query strings and the positive control are sent to Google. Avoid sending private passages. The supported processed form uses plain alphanumeric components, single spaces or ASCII hyphens, with up to seven tokens. The explicit `[x - y]` form is accepted. Duplicate keys and other operator syntax fail validation. The client currently preserves case.

For a primary hyphen measurement, use `[x - y]` with brackets and spaces. A single term such as `over-correction` uses that primary encoding. The unspaced bracket query `[over-correction]` is a distinct sensitivity check. Unbracketed spaced minus may be treated as an arithmetic operator. These query forms do not identify the typography on every printed page.

English is the tested research pathway. Other corpus selectors need their own tokenizer and positive-control checks before scientific use. For non-English queries, specify a corpus and positive control, for example `--corpus fr --control le`.

## Python interface

```python
from usage_frequency import fetch, verify

counts = fetch("run-01", families=["long+standing"], terms=["data science"])
assert verify("run-01") == counts
```

## Outputs and interpretation

A Viewer run contains `annual.csv`, `series.csv`, `manifest.json`, `requests.jsonl` and content-addressed raw responses. Annual rows record the key, channel, requested expression, expected label, corpus, year, status, fraction, rate per billion and response digest. Fractions use the denominator for that query order. Summary means weight each included year equally. The output does not infer counts or spelling shares.

A returned zero is an observed value supplied by the index. An unavailable series has blank values. Do not convert missing observations to zero. A returned flat series is flagged for confirmation. The [Viewer documentation](https://books.google.com/ngrams/info) describes limitations involving rare strings, tokenization and temporary flat responses.

The operator uses the public Viewer endpoint with smoothing set to zero. The endpoint can change. Treat retrieval time, exact request and response digest as the observation identity. A corpus parameter does not establish an immutable release. Agreement of positive controls across batches is diagnostic and does not guarantee a fixed release. Requests are serial, by default with eight or fewer target expressions plus a positive control per batch and a 2.1-second pause. HTTP 429 stops retrieval. Wait for service recovery and avoid concurrent clients for the same workload. For large studies, consider the versioned export route.

Archive verification follows the control precision recorded by the original operator. Versions 1.0.0 and 1.0.1 used binary floating point. Version 1.0.2 checks decimal values before conversion. Verification also checks that query lists are arrays and totals are integer counts.

Set `USAGE_FREQUENCY_CACHE` or `--cache` to choose cache storage. Restart an interrupted command with the same options to reuse successful batches. `--offline` requires verified cached responses for every batch. `--refresh` requests current data. Existing runs are preserved. The verifier replays saved responses without network access. Preserve the manifest hash separately when tamper evidence is needed.

## Versioned counts

The `v3` command reads selected local Google Books Ngram dataset shards and verifies supplied file pins. Use the [official v3 indexes](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html) to locate source files. The manifest declares each file, order, compressed digest and corresponding totals digest. Corpus and release identifiers are declarations that must be checked against the index. A scan of selected shards does not establish corpus-wide absence. The English v3 totals end in 2019. Do not pad later years with zeros.

The `align` command accepts CSV or JSONL observations with source, canonical key, variant form, variant type, year and integer match count. It distinguishes missing, unavailable, explicit zero and positive observations. A missing, null or empty status is inferred from the count. An invalid status causes an input error. For incomplete years, inspect the lower and upper bounds across active variants.

Use `--assume-compatible-exclusive-counts` only for mutually exclusive events in one counting universe. In Python, set `assume_compatible_exclusive_counts=True` under the same condition. A complete year with a positive total then yields each form's share of that total. For example, one occurrence in a trillion gives `1e-12`. Preserve the original integer counts as the exact reference. Leave certification off for Viewer fractions, independently normalized orders and overlapping book counts.
