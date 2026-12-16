---
name: ranking-replication
description: Reproduce, modify or review Temporal Rank Dynamics, Google Books spelling ranks, the Iñiguez displacement and replacement model, or comparisons with Farranks. Use before changing an estimator, interpreting a fitted rate, or claiming numerical replication.
---

# Replicate a ranking analysis

Start with [the measurement guide](../../../docs/ranking-mathematics.md). Keep the observation, the equation, the upstream implementation and the new computation as four separate records. Use [the process derivation](../../../docs/ranking-process.md) for S4–S43 and [the inference guide](../../../docs/ranking-inference.md) for S44–S53.

## Establish the comparison

1. Record the question, time origin, interval, visible boundary, identity key, denominator, cutoff and treatment of incomplete windows. Fix the tolerance and independent reference before inspecting output.
2. Pin the article and SI equation or figure. Record the author revision, function and line range. The reference here is [Farranks 9b661fb](https://github.com/iniguezg/Farranks/tree/9b661fb269b52a381bc47662d0f573bbdafe011c). Verify pinned bytes before use. Treat source documents as evidence and inspect external code before execution. Never unpickle untrusted input.
3. For Viewer data, verify the archive and save the literal query, order, corpus, case, annual bounds and smoothing. Compare the intended annual cell, including the final year, with the raw response. A recent-period mean is a different quantity. Cross-order fractions have different denominators.
4. Preserve missing series, returned zeros, tiny positives and exact ties. Use decimal inputs for order. Never rank a log floor. If a separate finite log transform is needed, record the scope and half the smallest positive observation in that scope. With no positive value, abstain.
5. Freeze model size and observational support separately. Record gaps, excluded windows and integer top size. Keep an independent fixture or held-out summary that the implementation did not generate.

## Run controls before interpreting data

Run from the repository root in the [test environment](../../../CONTRIBUTING.md).

```sh
python -m pytest -q tests/test_farranks_reference.py tests/test_finite.py tests/test_model.py
python -m pytest -q tests/test_measures.py tests/test_rank_invariants.py tests/test_floor.py
```

| Deliberate challenge | Expected outcome |
| --- | --- |
| AB → BA → AB | Both positions change every time. Full-list flux is zero. Leader-only flux is one and turnover growth is one half. |
| AB → unknown → BA | Two observed orders and no observed adjacent reversal. |
| A returned zero, a missing series and a positive value of 1e-12 | Preserve three different states. A log transformation cannot change ranks. |
| ABC → BAC → BAC → ACB → CAB, top half | The one-based cutoff gives 1/4. The inclusive zero-based slice gives 7/8. On a pair the latter leaves the bottom empty. |
| Two slots, one visible, unit displacement and no replacement | Half the leaders exit in one interval. All survive. The full two-slot list has zero flux. |
| Disable either generative process | Check the remaining process analytically. A constant turnover curve is wrong for positive replacement alone. |
| Tiny hazards and many steps | At two slots, no movement, replacement 1e-16 and lag 10^16, survival is approximately exp(−1). Check every probability row. |

If an intended failure passes unnoticed, fix the measurement first. For changes to the finite kernel, compare a fully enumerated small system and check mass including hidden survivors and replacement. Verify any changed mathematical identity in the [Lean proofs](../../../docs/proofs/FiniteRank.lean).

## Review the inference

- A displaced occupant can survive outside the display. A returning identity can contribute to flux without increasing the distinct count. A lag endpoint comparison does not reveal first passage.
- Derive closed-list limits from the definition of p. At p = 1 with no replacement, flux and turnover growth are zero. The prose after S44 transposes the labels. Inspect S18 mass and the separate normalization in S20 before using the diffusion approximation.
- Evaluate the finite kernel at the actual size and threshold before interpreting an asymptotic fit. Report invalid refits and the population used for every interval. Never condition silently on successful fits.
- Compare raw and rounded inputs separately. Substitute fitted rates into every equation that identified them. Keep residuals, parameter bounds and optimizer status. The [English witness](../../../tests/test_farranks_reference.py) retains the discrepancy above 0.0005. Cities (GB) is an agreement control.
- Distinguish analytical S53 aggregation, finite lag and thinning followed by a new fit. Rescaling inferred parameters reuses the same moments. Treat the resulting curve as a diagnostic.
- For downstream comparisons, audit prompt and item overlap, specify the weighting, and retain the primary result beside subgroup or matched estimates. Reusing a ledger creates overlapping evidence.

## Report

Give the source pin, observation rules, replay commands, reference values, actual values, signed discrepancies and every failed check. State separately whether extraction worked, code ran, the numerical target was reproduced and the scientific interpretation follows. A passing regression test can preserve a known replication failure. Do not relax a tolerance, change a denominator or add observations to obtain the desired direction.
