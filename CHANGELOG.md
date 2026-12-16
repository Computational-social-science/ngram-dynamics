# Changelog

## 0.1.0 — 2026-12-16

First combined distribution of Usage Frequency and Temporal Rank Dynamics.

- Acquire annual Viewer fractions, verify saved responses offline, and read dated local Google Books shards.
- Analyze per-year ranks, changes of leader, rank displacement, list membership and turnover.
- Keep zeros, missing series and positive measurements separate. Provide an optional numerical comparison with returned zeros and a half-minimum calibration for finite log inputs.
- Use the `ngram_dynamics` Python API, the individual operator modules or the `usage-frequency`, `trd` and `temporal-rank` commands.
- Include an animated Google Books case, synthetic examples and an offline regression suite.
