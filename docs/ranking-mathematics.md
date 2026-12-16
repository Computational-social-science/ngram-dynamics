# What changed in the ranking?

A list reads **A B C**, then **B A C**. Its leader changes. All three identities stay visible. If you publish only the leader, one identity leaves the displayed list and another enters. Both readings are correct. They have different denominators.

This guide connects [Iñiguez, Pineda, Gershenson and Barabási (2022), *Dynamics of ranking*](https://doi.org/10.1038/s41467-022-29256-x), the [Supplementary Information](https://pmc.ncbi.nlm.nih.gov/articles/PMC8960905/#Sec12), the authors’ [Farranks code at 9b661fb](https://github.com/iniguezg/Farranks/tree/9b661fb269b52a381bc47662d0f573bbdafe011c), and Temporal Rank Dynamics (TRD). The distinctions below matter most for lists of two or three spellings.

| Question | Where to start | Mathematical scope |
| --- | --- | --- |
| Which form led, how often did the leader change, and what crossed the boundary? | [Measurements below](#what-the-data-identify) and [the live example](https://computational-social-science.github.io/ngram-dynamics/) | SI S1–S3, Figs. S1–S7, measurements on actual lists |
| How can relocation, neighbor shifts and replacement generate these observations? | [From a microstep to a ranking](ranking-process.md) | Main Eqs. 1–4, SI Eqs. S4–S43, discrete transitions, continuum approximations and collective behavior |
| Can the rates be recovered, and how does observation frequency affect them? | [Inference and its limits](ranking-inference.md) | Main Eqs. 5–6, SI Eqs. S44–S53b, fitting, rescaling, fluctuations and sampling |
| How should I check a two- or three-item model? | [Finite example](#an-exact-check-for-a-short-list) and [verification cases](#checks-against-farranks) | Full finite Markov transition, no continuum approximation |

## What the data identify

For $T$ equally spaced observations let $L_t=(a_{1t},\ldots,a_{N_0t})$ be an ordered list of distinct identities with visible membership $B_t$. Let $N_t$ count all identities seen through $t$. The generator uses $N$ simultaneous slots. The number of **ever observed identities** $N_{T-1}$ serves as an empirical proxy for $N$ in the fit. Replacements and hidden slots can make them different. A larger observation window can change the proxy.

S1 of the supplement defines the observation scheme. S2 describes the heterogeneous source lists and their sampling intervals (Table S1). The authors study 30 systems across six domains. Their comparison uses position and membership so that very different scoring systems can be compared. It does not require two domains to have commensurate raw scores.

In the spelling application, retain annual unsmoothed Google Books relative frequencies. Each n-gram order uses its own denominator. A cross-order comparison describes the returned fractions. It cannot be interpreted as a common-denominator count share or direct evidence of model training exposure. The paper supplies no automatic choice of a single historical winner. Report a date, the list boundary, observable support and reversals. A leader in 2022, the most frequent annual leader and the form with the largest integrated area can all differ.

### Scores, trajectories and displacement

For a positive score $s_i(t)$, SI Eq. S1 gives $f_i(t)=s_i(t)/\max_j s_j(t)$. This within-list scaling preserves order. TRD reports exact score pairs and a display ratio. The empirical mass at a score is its multiplicity divided by $N_0$. On strict lists each atom has mass $1/N_0$, so the normalized peak ratio is one at each atom. A histogram with bins would be a different summary.

The trajectory of identity $i$ is its observed rank $R_i(t)$, or $R_i(t)/N_0$ for display. In the generator $r=R/N$ instead. A hidden rank is unknown. An item moving from 3 to 1 has signed displacement $-2$. The empirical row $P_{RX}$ counts the fraction of windows in which the original occupant of rank $R$ ends at $X$. Its denominator includes exits, recorded as a separate outside category. No identity is assigned a fictitious last rank.

### Flux, turnover and changes

For a complete panel, SI Eqs. S2–S3 give

$$
F_t=\frac{|B_{t-1}\setminus B_t|}{N_0},\quad
F=\frac{\sum_{t=1}^{T-1}F_t}{T-1},\quad
o_t=\frac{N_t}{N_0},\quad
\dot o=\frac{N_{T-1}-N_0}{N_0(T-1)}.
$$

At a given position, out-flux $F_R^-$ counts former occupants now outside, and in-flux $F_R^+$ counts new occupants who were outside. Each is divided by $T-1$. Their means over ranks both equal $F$ by fixed list size. A returning identity counts as an entrant and contributes zero new identities. Thus $\dot o\le F$. In the sequence A → B → A with only the leader displayed, $F=1$ and $\dot o=1/2$.

$$
C_R=\frac{\sum_{t=1}^{T-1}\mathbf{1}[a_{R,t-1}\ne a_{Rt}]}{T-1}=1-P_{RR}.
$$

A change can also be a move within the visible list, so $F_R^-\le C_R$. Diversity counts distinct occupants of a position. Farranks includes time zero. SI §S3.5 writes the range as 1 through $T-1$ but divides by $T$. TRD reports both the inclusive measure and the literal SI convention under `si_written`.

### Inertia and surprise

Define $m=\lfloor cN_0\rfloor$ and regions $A^+_t$ (first $m$ ranks) and $A^-_t$ (remaining visible ranks). TRD floors a nonintegral cutoff to implement the inequality $R\le cN_0$. For lag $\ell$ and eligible origins $W_\ell$,

$$
S^{ij}_{\ell}=
\frac{\sum_{t\in W_\ell}|A^i_t\cap A^j_{t+\ell}|}
{|W_\ell|\,|A^i|},\qquad i,j\in\{+,-\}.
$$

Inertia is $S^{++}$ and surprise is $S^{-+}$. The two visible destinations can sum to less than one. TRD also counts the outside outcome. When $m=1$, $S^{++}_1=1-C_1$ on the same support. An identity may drop and return before the endpoint. Inertia cannot establish uninterrupted residence.

For annual data the default requires positive, strictly ordered observations. A returned zero, a missing series and a tie have different evidence status. The optional log floor never sorts the data. TRD samples every stride from the calendar origin and rejects windows crossing an unranked original year. It pools turnover growth within uninterrupted stretches and reports cumulative observed identities separately. Empty denominators give null. These are explicit [TRD observation rules](temporal-rank.md), extensions to the paper’s complete-panel setup.

## An exact check for a short list

```python
from ngram_dynamics import finite_observables

full = finite_observables(2, 2, tau=1, nu=0)
leader = finite_observables(1, 2, tau=1, nu=0)
assert full["mean_flux"] == 0
assert full["by_rank"][0]["position_change"] == 0.5
assert full["top_inertia"] == 0.5
assert leader["mean_flux"] == 0.5
assert leader["by_rank"][0]["replacement"] == 0
```

With two slots, a relocation flips their order in two of four choices. There are two microsteps per observation. The probability of exactly one flip is $2(\tau/2)(1-\tau/2)$. At $\tau=1$ the leader changes half the time. The continuous S43 prediction at $p=1,c=1/2$ instead gives inertia $(1+e^{-1})/2\approx0.684$. A finite list can satisfy the generative rules exactly while failing the large-list inversion. See the [counting identities in Lean](proofs/FiniteRank.lean).

The finite calculation is conditional on supplied parameters. It propagates the original identity through all $N$ slots for $N\ell$ updates. It uses floating-point matrix powers with cubic time per multiplication and quadratic storage. Use it for small systems. A single tagged trajectory does not supply a joint distribution over whole permutations or the count of all identities ever seen.

## Checks against Farranks

The source links below are pinned. The package implements the mathematics independently. Its tests use fixed numerical witnesses and enumerated transitions without requiring the authors’ code or downloading their datasets.

| Source operation | TRD counterpart | Important distinction |
| --- | --- | --- |
| [Flux, rank and openness](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L17-L117) | [Annual measures](../src/temporal_rank/measures.py) | Disclose initial observation and the support of each denominator |
| [Displacement and success](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L118-L219) | Displacement, region matrix and inertia | The zero-based inclusive slice takes one more rank than the primary cutoff |
| [Sampling](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L220-L260) | Stride applied to actual annual ranks | Empirical resampling differs from a parameter prediction under S53 |
| [Null model](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L24-L90) and [theory](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L248-L458) | [Finite predictions](../src/temporal_rank/finite.py), [simulation](../src/temporal_rank/validation.py) and [moment model](../src/temporal_rank/model.py) | Separate exact updates, stochastic simulation and large-system approximations |
| [Fitting](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L459-L550) | S45–S46 inversion and residuals | Preserve a failed fit. Alternative upstream MLE routines are outside this implementation |

**Threshold witness.** For ABC → BAC → BAC → ACB → CAB, the top identity persists once in four transitions. The first two positions retain 7 of 8 occupants, giving 0.875. With $c=0.5$, TRD reports 0.25 and also exposes 0.875 under `farranks_zero_based_inclusive`. For AB → BA → AB → AB, the inclusive slice consumes both ranks. The original surprise denominator vanishes. TRD keeps that denominator explicit and the primary one-item inertia is $1/3$.

**Parameter witness.** With the authors’ full-precision English summary, their bounded search yields $\tau=0.1565587680$ and $\nu=0.0028516483$. Substitution gives a signed flux residual of $-0.0004482492$. Solving the moment equations gives $\tau=0.1571735191$ and $\nu=0.0028504729$ with a residual below $10^{-12}$ in magnitude. The difference in $\tau$ exceeds 0.0005. The separate comparison using rounded table inputs also misses that tolerance. For Cities (GB) the full-precision results agree at $\tau=0.1015032303,\nu=0$. These are bounded checks of two parameter records. They establish neither full Table S2 reproduction nor the model’s suitability for a given spelling family.

Run the [source comparisons](../tests/test_farranks_reference.py), [finite controls](../tests/test_finite.py) and [inverse checks](../tests/test_model.py) with the package test environment.

```console
python -m pytest -q tests/test_farranks_reference.py tests/test_finite.py tests/test_model.py
```
