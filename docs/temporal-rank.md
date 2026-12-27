# Temporal rank dynamics

The [eight-language example](multilingual-observations.md) shows how to match annual transitions and check the evidence for a common denominator.

Temporal Rank Dynamics (TRD) analyzes annual variant frequencies. It reports yearly ranks, rank occupant changes, leader runs and entry or exit from a displayed list. The empirical definitions follow [Iñiguez, Pineda, Gershenson and Barabási (2022), *Dynamics of ranking*, Nature Communications 13, 1646](https://www.nature.com/articles/s41467-022-29256-x), including Fig. 1 and [Supplementary Information §§S3.1–S3.6](https://pmc.ncbi.nlm.nih.gov/articles/PMC8960905/).

## Install and run

```powershell
python -m pip install ngram-dynamics==0.2.1
trd --version
trd examples/variants.csv --endpoint 2004 --lags 1 2 --diagnostics
```

The distribution requires Python 3.11 or later and includes both `trd` and `temporal-rank`, plus the `temporal_rank` Python package. The report is JSON on standard output. `--start-year` and `--endpoint` set inclusive calendar bounds. `--top-k 1` restricts analysis to the leader. Set the displayed list boundary before inspecting outcomes because the available years and list definition determine the estimand.

The example CSV at [`../examples/variants.csv`](../examples/variants.csv) is synthetic. It changes leader twice, has a gap, and then records another observation.

## Input and Python interface

Supply CSV with exactly the columns `group,year,variant,frequency`, with one row per group, calendar year and variant. Fractions range from zero to one. A blank means an unavailable series or year. A measured zero remains zero. Include at least one in-window row for each variant, including variants with no available frequencies. An omitted year remains a gap. Duplicate keys and invalid fractions fail validation.

```python
import csv
from temporal_rank import analyze, diagnose

with open("examples/variants.csv", encoding="utf-8-sig", newline="") as stream:
    result = analyze(csv.DictReader(stream), endpoint=2004)
print(result["groups"][0]["position_changes"])
print(diagnose(result)["groups"][0]["endpoint"])
```

To analyze a complete exported Viewer run, use `trd RUN_DIRECTORY --viewer-family over+correction --endpoint 2022`. This mode verifies the run offline and selects the three primary channels of one family. Install `ngram-dynamics` to use both acquisition and ranking commands from the same distribution.

## Interpreting results

Ordinary ranks require distinct positive observations for a complete list. Ties and incomplete lists are not treated as complete rankings. Transitions compare adjacent years only. A gap yields a null transition, and no estimate spans a gap. For retained items, displacement is new rank minus old rank, so a negative value is a rise. `position_changes` is the fraction of comparable adjacent lists whose occupant at a rank changes. Zero denominators are JSON null.

With `--diagnostics`, the report summarizes missing and zero cells, tied years, leader runs, observed changes, denominator counts and the endpoint order or abstention. Issue counts can overlap. Per-year status prioritizes missingness, then zero, then positive ties. A third missing variant can make the full order unknown while another pair remains comparable. A leader always refers to a date or a specified run. These summaries do not establish significant population change or a permanent winner. A rank occupant can change in a closed list. Entry to a truncated list can come from a lower rank in the same fixed universe.

`--lags 1 2 5 --stride 1 --c 0.5` requests lags of one, two and five sampling steps. A stride of two samples every second year from the calendar start. Only windows with all intervening annual ranks enter those estimates. A variant may drop and return inside a fully observed window. Original annual leader runs remain available. The top region includes ranks 1 through floor(c times N₀). With three variants and c = 0.5, only rank 1 qualifies. Use the reported integer count at rounding boundaries.

| `groups[].measures` | Source and interpretation |
| --- | --- |
| `fitness`, `rank_trajectories` | SI §§S3.1–2. Scores divided by the current leader’s score, discrete mass at each observed score, rank and relative position. The mass distribution is unbinned. |
| `flux`, `turnover` | §§S3.3–4. Entry and exit by rank and exits over time. Cumulative observed membership counts a return only once. Growth rates use new members within each continuous stretch and its transition denominator. |
| `change`, `diversity`, `displacement` | §S3.5 and Fig. S9. Occupant changes, distinct occupants and one-step destination probabilities including exits. Diversity counts the initial observation as in Farranks. `si_written` also reports the convention excluding time zero in the printed range. |
| `success_surprise`, `inertia` | §S3.6. Top and bottom transitions include outside-list mass. Inertia is the probability of ending in the top region given a top start. The [author code](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L173-L216) uses a zero-based inclusive slice. Its separate comparison field can leave an empty bottom region for pairs. |
| `sampling` | §S5.3. Calendar origin, stride, sampled dates and comparable transitions. Each lag also reports excluded windows with interior gaps. |

## Zeros and finite log inputs

An observed zero is distinct from missing data. By default, zero is retained in the input but is not eligible for the positive-only ordering. `--compare-zeros` adds a separate numeric comparison. It treats an observed zero as below a positive value, leaves two zeros tied and keeps missing observations unordered. It compares consecutive calendar years. Use `--top-k 1` to count leader changes alone.

When a finite log input is needed, the optional calibration uses ε = min(f > 0) / 2 over the complete available panel for one corpus, snapshot and target time window. The calibration applies only to the supplied observations. Recalculate when the corpus, snapshot, target interval or available positive observations change. The stored observations and positive-only ordering are not changed. If no positive value exists, calibration is undefined.

For CSV, provide one source using `--corpus`. For Viewer input, the run supplies corpus and snapshot provenance. Run the following commands from the repository root.

```powershell
trd examples/variants.csv --endpoint 2004 --diagnostics --compare-zeros
trd examples/variants.csv --endpoint 2004 --log-floor --corpus synthetic
```

The `--log-floor` option exports half the smallest positive in-window fraction as a separate log input calibration. It is available with the dynamics method. For CSV it requires a single `--corpus` identifier. The Viewer adapter calibrates against the verified complete export and records its manifest digest.

A verified Viewer run uses all its primary family channels and individual term queries in the selected years, even when displaying just one family. The alternate bracket channel is excluded. A raw CSV must contain one source. The minimum pertains to the available observations. A new source or time window requires a new calibration.

When `--viewer-family` and `--log-floor` are used together, one verification supplies both calculations with the same in-memory snapshot. Separate calls to `analyze_viewer` and `calibrate_viewer` verify the files again.

```python
from decimal import Decimal
from temporal_rank.floor import FloorScope, calibrate_floor

scope = FloorScope("en", "illustrative-snapshot", 1800, 2022)
cal = calibrate_floor(["0", None, "1e-12", "4e-8"], scope=scope)
assert cal.epsilon == Decimal("5e-13")
assert cal.log_input(0, scope=scope) == cal.epsilon
assert cal.log_input("1e-12", scope=scope) == Decimal("1e-12")
assert cal.log_input(None, scope=scope) is None
```

The example uses a synthetic minimum of 10⁻¹². Supply the actual annual values and a stable snapshot identifier for analysis. `calibrate_floor` accepts a streaming iterable of values already restricted to the scope. `calibrate_report` pools the groups in a plain dynamics report. `calibrate_viewer` verifies the declared export, including the manifest SHA-256. With no positive observation the calibration is undefined. Recalibrate if any new positive value falls below the original minimum. The procedure changes only the separate input supplied by `log_input`. The stored data, observed ordering and the positive-only trend model remain unchanged.

## Optional trend method

Install the optional dependencies with `python -m pip install "ngram-dynamics[trend]==0.2.1"` and select `--method trend`. This fits a local linear trend to jointly positive log ratios. It uses exact diffuse initialization, pointwise 95% smoothed-level intervals and a separate [Benjamini–Yekutieli](https://doi.org/10.1214/aos/1013699998) screen at the endpoint. Inference depends on the model, fitted variances and co-positive observations. Nonrandom zeros, sparse support and unknown sampling error limit interpretation. The interval estimates a latent level. It cannot date a historical crossing exactly. The cited method is [Bigler and Bugmann (2018), equations 5–8](https://www.nature.com/articles/s41598-018-27893-1).

## Related calculations

The observed direction in a trend report uses the original decimal values. The annual `fractions` field preserves those values as strings or nulls. The `frequencies` field holds the floating-point inputs for estimation. Fractions closer than one floating-point step can have the same displayed model input. A true positive below the model's numerical range stops the optional fit. The default empirical ranks remain available.

For a visible list of 50 items, a top fraction of 0.58 selects 29 ranks. Measurements, fitted-model diagnostics and simulations all apply the floor to the same decimal product.

`temporal_rank.integrate` computes trapezoidal areas from aligned annual fractions. Zeros are observations. Missing endpoints break integration. Linear interpolation separates positive and negative areas at a crossing. This area does not affect the default rank ordering.

In a trend report the area calculation takes differences of the original decimal levels before conversion to floating point. For example, constant levels of 0.100000000000000001 and 0.1 over one year give a net area of 1e-18. For much smaller differences an exported magnitude can still round to zero. Use `signal_status` and `leader_intervals` to distinguish this case from equal inputs.

The package also exposes empirical measures and optional model calculations. The paper's generative model relates flux and turnover growth to displacement and replacement. In a closed list, p = 1, entry and growth are zero, so those two summaries alone do not identify displacement rate. These model calculations are separate from the observed ranks.

## Small lists and reproducibility

Use [the mathematics guide](ranking-mathematics.md) for the source equations, [finite process](ranking-process.md), [inference limits](ranking-inference.md) and pinned author-code comparisons. The [replication skill](../.agents/skills/ranking-replication/SKILL.md) includes executable checks.

```python
from ngram_dynamics import finite_observables

forecast = finite_observables(n0=1, n=2, tau=1, nu=0, lag=1)
assert forecast["by_rank"][0]["alive_outside"] == 0.5
assert forecast["by_rank"][0]["replacement"] == 0
```

The [finite counting proof](proofs/FiniteRank.lean) covers displacement counts, the closed pair and the two-interval survival correction. Supply a small generator size explicitly. Predictions under supplied rates do not assign historical leaders.

## Verification

The [rank changes](proofs/RankChange.lean), [rank measures](proofs/RankMeasures.lean) and [intervals](proofs/Intervals.lean) proofs cover selected mathematical identities using Lean 4.36.0 and Std. They complement the Python regression tests.
