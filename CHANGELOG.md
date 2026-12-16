# Changelog

## 0.1.1 — 2026-12-16

- Keep distinct Viewer decimals separate in the annual export, rank order and observed trend direction. Preserve tiny positive values and compute descriptive means with 34-digit decimal arithmetic.
- Reject duplicate response keys, inconsistent request metadata and truncated requested v3 records. Validate each Viewer batch before saving it to the cache. A failed refresh preserves the last valid response for that URL.
- Apply the same integer cutoff to empirical and simulated top lists. At a fraction of 0.58 in a 50-item list, both use 29 items.
- Avoid cancellation in log ratios and preserve evidence of unequal endpoints when a tiny integrated area rounds to zero.
- Read earlier Viewer 1.0.0 and 1.0.1 exports using their original encoding. New exports use Usage Frequency 1.0.2. The bundled TRD version is 0.2.1.
- Compare the unsmoothed curves and annual ranks in the [interactive explorer](https://computational-social-science.github.io/ngram-dynamics/).

## 0.1.0 — 2026-12-16

First combined distribution of Usage Frequency and Temporal Rank Dynamics.

- Acquire annual Viewer fractions, verify saved responses offline, and read dated local Google Books shards.
- Analyze per-year ranks, changes of leader, rank displacement, list membership and turnover.
- Keep zeros, missing series and positive measurements separate. Provide an optional numerical comparison with returned zeros and a half-minimum calibration for finite log inputs.
- Use the `ngram_dynamics` Python API, the individual operator modules or the `usage-frequency`, `trd` and `temporal-rank` commands.
- Include an animated Google Books case, synthetic examples and an offline regression suite.
