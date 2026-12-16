# Changelog

## 0.2.0 — 2026-12-16

- Add `finite_observables` to both Python entry points. It separates visible moves, hidden survivors and replacement in a small finite system. It reports top inertia, position changes and lag-one flux.
- Stabilize small rates in open-list inversion, long-lag survival and S53 subsampling. Preserve tiny turnover growth and report fits outside numeric resolution.
- Publish the [mathematical guide](docs/ranking-mathematics.md) and [project skill](.agents/skills/ranking-replication/SKILL.md). The tests retain disagreement with the English Table S2 estimate and agreement for Cities (GB). The suite also checks the two top-region conventions and enumerates finite trajectories.
- Bundle TRD 0.3.0 with Usage Frequency 1.0.2. Empirical rank defaults and Viewer archive formats are unchanged.

## 0.1.2 — 2026-12-16

- Preserve small positive shares of compatible, mutually exclusive counts. A count of one in a trillion now exports as `1e-12` instead of rounding to zero. The Python alignment API requires an explicit boolean for count compatibility.
- Reject malformed observation statuses, truncated input tables and target volume counts above the yearly total. Report corrupt compressed shards without writing a partial result.
- Check the rank and zero policies against 1,671 enumerated cases involving ties, missing years, reversals, lag windows and membership changes.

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
