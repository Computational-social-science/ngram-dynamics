# The ranking process behind temporal rank dynamics

Iñiguez, Pineda, Gershenson and Barabási (2022) start with observed rankings and introduce a generative model with two random updates. This guide derives the finite model and follows its approximations. Numbers prefixed by S refer to the Supplementary Information (SI). Page numbers are the printed supplement pages. [Article, Eqs. (1)–(6)](https://barabasi.com/media/I-iguez_et_al-2022-Nature_Communications.pdf) · [Publisher's article and Supplementary Information](https://www.nature.com/articles/s41467-022-29256-x)

## What a ranking records

Write $A_j$ for the identities in the $j$-th displayed list, of size $N_0$. Rank $R=1$ is highest. An observed rank coordinate is $R/N_0$. Equation (S1) defines fitness by dividing the score by the maximum score in the same observation. The fitness distribution gives the mass of each value and $P_f/P_m$ divides those masses by their maximum. An identity's trajectory records its rank only when it is visible. [SI §§S1 and S3.1–2, Eq. (S1), pp. 2 and 6–8](https://www.nature.com/articles/s41467-022-29256-x)

| Observed measure | Calculation on a complete observation grid |
| --- | --- |
| Flux, §S3.3 and (S2) | $F_j=\lvert A_{j-1}\setminus A_j\rvert/N_0$, averaged over $T-1$ transitions for $F$. Entry and exit counts agree because both sets have the same size. At rank $R$, out-flux follows the previous occupant and in-flux checks whether the current occupant was outside the list one observation earlier. |
| Turnover, §S3.4 and (S3) | $N_j=\lvert\bigcup_{i=0}^j A_i\rvert$ and $o_j=N_j/N_0$. A return adds zero to the cumulative count. The mean turnover rate is $(o_{T-1}-1)/(T-1)$. |
| Change and diversity, §S3.5 | $C(R)$ averages the indicator that the occupant of rank $R$ changed. Diversity counts distinct occupants of a rank. The SI describes counting from $j=1$ and dividing by $T$. Farranks includes $j=0$. |
| Displacement, §S4.2 and Fig. S9 | Fix an origin rank and count endpoint destinations over comparable transitions. A visible destination has a signed displacement $X-R$. Visible histogram mass can be below one because some original occupants are absent at the endpoint. |
| Inertia, §S3.6 | Choose $m=\lfloor cN_0\rfloor$, with ranks $1,\ldots,m$ in the top region. $S^{++}_\ell$ is top-to-top identities divided by all top starts over eligible $\ell$-lag windows. The endpoint criterion permits interim exits and returns. |

For example, $[a,b]\to[b,a]$ changes both positions with zero flux. Showing only rank 1 gives full flux for the same transition. If the next leader is $a$, flux is again one and the cumulative number of leaders stays at two. [SI §§S3.3–6, Eqs. (S2)–(S3), pp. 8–12](https://www.nature.com/articles/s41467-022-29256-x)

[The package's annual operator](temporal-rank.md) adds explicit missingness, positive-only ordering, a separate returned-zero comparison, and calendar-safe lags. A sampled transition requires every original annual ranking in its window. Each observable stretch has its own turnover-rate baseline, and stretches contribute according to their transition denominators. Cumulative sampled discovery counts a return only once across the calendar. Displacement and success tables retain outside-list mass explicitly. Empty denominators give `None`. [Annual measurement](../src/temporal_rank/dynamics.py) · [Sampled measures](../src/temporal_rank/measures.py) · [Farranks empirical routines](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L17-L260)

## The finite system

The model maintains $N\ge N_0$ occupied ranks and displays the first $N_0$. Write $h=1/N$, $p=N_0/N$, $r=Rh$, and $x=Xh$. The time of microstep $s$ is $t=sh$, so one observation interval contains $N$ microsteps. Each microstep independently attempts an insertion move with probability $\tau$ and a replacement with probability $\nu$. For a move, choose the source and insertion rank independently and uniformly from $1,\ldots,N$. The chosen identity can land in its original position. For replacement, choose a rank uniformly after the move and insert a previously unseen identity. Replacement removes the old identity permanently. [SI §S4.1, pp. 13–14 and Fig. S8](https://www.nature.com/articles/s41467-022-29256-x) · [Farranks `null_model`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L24-L90)

### Count source and insertion choices

Track a tagged identity at rank $R$. Conditional on a move attempt, there are $N^2$ equiprobable ordered source and insertion choices. Choosing the tag itself contributes exactly one choice to **each** destination $X$, including $R$. Choosing a different identity gives these counts.

| Destination of tagged identity | Choices when another identity is selected |
| --- | --- |
| $R-1$ | $(R-1)(N-R+1)$, moving a source above the tag to an insertion rank at or below the tag's original rank |
| $R$ | $(R-1)^2+(N-R)^2$, removing and inserting on the same side |
| $R+1$ | $(N-R)R$, moving a source below the tag to an insertion rank at or above the tag's original rank |

Divide these local counts by $N^2$ to get $D_{RX}$. The three counts sum to $N(N-1)$, the number of choices selecting another identity. The first count vanishes at $R=1$ and the last at $R=N$, enforcing the finite boundary. Let $J_{RX}=1/N$ and let $I$ denote the identity matrix. Equations (S4)–(S6) give the move-plus-hold matrix $M=(1-\tau)I+\tau(hJ+D)$. Every row sums to one. Reversing an insertion from $a$ to $b$ gives the insertion from $b$ to $a$, so $M$ is symmetric and preserves the uniform law. [SI §S4.2, Eqs. (S4)–(S6), pp. 14–15](https://www.nature.com/articles/s41467-022-29256-x)

The tag is replaced with probability $\nu h$ whatever its rank after moving. The live one-microstep kernel is $K=(1-\nu h)M$. The live destination law from $R$ is row $R$ of $K^s$ and its row sum is exactly $(1-\nu h)^s$. An absorbing replacement destination receives the remainder. Survival tends to $e^{-\nu t}$ at fixed $t$ as $N\to\infty$. The conservative movement law $Q=e_RM^s$ equals the destination law conditional on survival whenever survival is positive. Expanding $Q_{s-1}M$ gives the uniform source and tridiagonal terms in (S11). Expanding $P_{s-1}K$ gives (S9), with the uniform source weighted by the live mass at $s-1$. [SI §S4.2, Eqs. (S7)–(S11), pp. 15–17](https://www.nature.com/articles/s41467-022-29256-x) · [Package finite matrix power](../src/temporal_rank/model.py)

### Uniform jumps and local shifts

The tag is chosen as mover with probability $\tau h$ per microstep. Let $B=M-\tau hJ$ and $b=1-\tau h$. Then $B$ is symmetric and tridiagonal with row sum $b$, and
$$
M^s=B^s+(1-b^s)J.
$$
At its first selection the tag lands uniformly. All subsequent moves preserve that law. With no selection, other movers shift the tag by at most one position per microstep, and $B^s$ accounts for those paths. The uniform mass per rank is $L_s=h(1-b^s)$ with recurrence $L_s=\tau h^2+bL_{s-1}$. The local component follows $D_s=D_{s-1}B$ and has mass $b^s$. These recover the discrete results in (S12)–(S16). The paper's Lévy analogy describes a flat, bounded law of **signed** offsets conditional on a starting rank. The allowable signed offsets depend on the starting rank. [SI §S4.3, Eqs. (S12)–(S16), pp. 17–18](https://www.nature.com/articles/s41467-022-29256-x)

### Interior Gaussian approximation

Equation (S17) represents the local lattice mass as a density times $h$. The SI writes the Wright–Fisher-type equation $\partial_tD=\alpha x(1-x)\partial_x^2D$, with $\alpha\simeq\tau h$, an initial point mass and zero boundary values for that density. Its separated spatial equation is $\alpha x(1-x)u''+\lambda u=0$. The SI describes a Frobenius eigenfunction construction and then uses a local approximation. Freeze $x(1-x)$ at the initial rank $r$, use a Gaussian heat kernel of variance $\sigma_t^2=2\tau h\,r(1-r)t$, and set its mass to $e^{-\tau t}$. With $G(x;r,\sigma^2)$ the Gaussian density, this gives
$$
P_{RX}(t)\simeq e^{-\nu t}h
  \left[1-e^{-\tau t}+e^{-\tau t}G(x;r,\sigma_t^2)\right].
$$
Substituting the Gaussian gives (S22), the approximation in main Eq. (1) at the diffusion scale of main Eq. (2). The peak should span several lattice sites and be narrow relative to the distance to the ends and the scale of variation of the coefficient. Near the extreme ranks, the finite kernel still allows moves into the interior. At $\tau=0$ or $t=0$ the surviving law is a point mass and the density formula is singular. Farranks `change_theo` uses the penultimate coordinate for the full-list bottom and clips negative change values. [SI §S4.3.1, Eqs. (S17)–(S22), pp. 19–20 and footnote 5](https://www.nature.com/articles/s41467-022-29256-x) · [Farranks displacement and change formulas](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L364-L431)

**Mass check on the printed PDE.** Set $a(x)=x(1-x)$. For a smooth density with the stated Dirichlet conditions and vanishing $aD_x$ at the ends, integrating (S18) twice by parts gives $d\int D/dt=-2\alpha\int D$. The exact discrete (S16) gives large-$N$ mass decay $e^{-\tau t}$, whereas $2\alpha\simeq2\tau/N$. Expanding the spatial terms of (S15) gives $(D_s-D_{s-1})/h=-\tau D+\tau h(aD''+a'D')+O(h^2)$ on a smooth interior profile, with derivatives at the old time. The loss and first derivative terms are absent from the printed (S18). Equation (S20) supplies the intended leading mass separately. The finite kernel provides the boundary-safe calculation. [SI Eqs. (S15)–(S20), pp. 18–19](https://www.nature.com/articles/s41467-022-29256-x)

## Endpoint flux, change and inertia

Let $V=\{1,\ldots,N_0\}$, $H=\{1,\ldots,m\}$ and $P_{RX}=(K^s)_{RX}$. For a tag initially visible,
$$
\begin{aligned}
\text{outside alive}_R &= \sum_{X>N_0}P_{RX},\\
\text{replacement} &=1-(1-\nu h)^s,\\
\text{endpoint exit}_R &=1-\sum_{X\in V}P_{RX},\\
C_R(t)&=1-P_{RR},\\
S^{++}_t&=\frac1m\sum_{R\in H}\sum_{X\in H}P_{RX}\qquad(m>0).
\end{aligned}
$$
Endpoint exit adds outside-alive and replacement probabilities. Averaging it over visible origin ranks gives mean flux at $t=1$. Position change also counts surviving moves to different visible positions. For $S^{ij}_t$, average over origins in region $i$ and sum destinations in region $j$. Equations (S23), (S28) and (S42) present the corresponding fixed-origin sums. Substituting (S22) into the diagonal complement gives (S41),
$$
C_R(t)\simeq 1-e^{-\nu t}\left[h(1-e^{-\tau t})+
                  e^{-\tau t}\sqrt{\frac{h}{4\pi\tau r(1-r)t}}\right].
$$
Within the Gaussian approximation, a larger $r(1-r)$ widens the local peak and lowers diagonal retention, so change is largest mid-system. In the exact homogeneous model, the full rank-space diagonal is symmetric under $R\mapsto N+1-R$. A visible prefix with $p<1$ can hide part of that symmetry. [SI §§S4.4 and S4.6–7, Eqs. (S23), (S28), (S41)–(S42), pp. 21–22 and 25–26 and Fig. S14](https://www.nature.com/articles/s41467-022-29256-x)

Summing (S11) over an interval $[a,b]$ on the rank grid gives (S24). The uniform source is proportional to the interval's size. The local part telescopes into two boundary differences, weighted by $(a-h)(1-a+h)$ and $b(1-b)$. Dropping those differences gives (S25). For a tag starting inside a region of size $M_A$, the resulting recurrence has solution $\rho+(1-\rho)(1-\tau h)^s$ for movement-only retention, where $\rho=M_A/N$. For the full display this is (S26) with $\rho=p$. Apply the survival factor and pass to exponentials:
$$
F\simeq 1-e^{-\nu}[p+(1-p)e^{-\tau}],
\qquad
S^{++}_t\simeq e^{-\nu t}[cp+(1-cp)e^{-\tau t}].
$$
These are (S27), main Eq. (3), and (S43). For an integer top region, compare with $\rho=m/N$. The dropped terms matter when the local peak overlaps a display or top cutoff. The approximation gives the same retention for all starting ranks within the region. The rank-dependent out-flux in (S29) substitutes the Gaussian in (S28), counts the uniform fraction $1-p$, and integrates the Gaussian tail over $[p,\infty)$, yielding $\tfrac12\operatorname{erfc}((p-r)/(\sqrt2\sigma_t))$. For $p=1$, the exact outside sum is empty. [SI §S4.4, Eqs. (S24)–(S29), pp. 21–22, and §S4.7, Eq. (S43), p. 26](https://www.nature.com/articles/s41467-022-29256-x) · [Farranks flux and success](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L248-L291) · [Farranks Gaussian out-flux](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L432-L458)

## Turnover requires a visit history

The SI defines $p_t=N_t/M_t$ in (S30), where $M_t$ counts all identities ever created, including replacements. After $s$ microsteps $M_t=N+\operatorname{Binomial}(s,\nu)$, so its mean is $N+\nu s$, the system-size factor in (S31). Equations (S32)–(S34) propagate a related quantity $w_X$, the probability that the **current** occupant of rank $X$ has visited the visible set. Set $w_X=1$ for $X\in V$. Outside, update by $w_X'=\sum_R w_R K_{RX}$, starting at zero. Averaging current occupants omits already-replaced identities. Using this average as $N_t/M_t$ is a closure for the historical quantity. [SI §S4.5, Eqs. (S30)–(S34), pp. 23–24](https://www.nature.com/articles/s41467-022-29256-x)

Sum over outside ranks and add the fixed visible contribution. The local part has a boundary correction proportional to $1-w_{N_0+1}$. Approximating $w_{N_0+1}\simeq1$ gives (S35). If $u=1-\nu h$, the closed recurrence for the average $z$ is
$$
z'=p[1-u(1-\tau h)]+u(1-p\tau h)z,\qquad z_0=p.
$$
With $q=u(1-p\tau h)$, the closed recurrence has solution $z_s=z_*+(p-z_*)q^s$ and $z_*/p=[1-u(1-\tau h)]/(1-q)$ when $q<1$. At fixed $t=sh$, $q^s\to e^{-gt}$, where $g=\nu+p\tau$. For $g>0$, $z_*/p\to A=(\nu+\tau)/g$. These are (S36)–(S37). The resulting turnover and its long-time limit are
$$
o_t\simeq(1+\nu t)\left[e^{-gt}+A(1-e^{-gt})\right],
\qquad
\frac{o_t-1}{t}\ \longrightarrow\ \nu A .
$$
These are (S38)–(S40) and main Eq. (4). The asymptotically linear form (S39) requires $gt\gg1$. The other approximations replace historical coverage with current occupancy and approximate the boundary profile. The SI derivation counts visits at microsteps. The simulator counts identities at observation snapshots, where brief visits can be missed. [SI §S4.5, Eqs. (S35)–(S40), pp. 24–25 and Fig. S13](https://www.nature.com/articles/s41467-022-29256-x) · [Finite simulator](../src/temporal_rank/validation.py) · [Farranks empirical turnover](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L87-L117)

A finite first-hit derivation can keep the historical visit count. Let $O=\{N_0+1,\ldots,N\}$. A tag starting at $R\in O$ hits $V$ alive within $s$ recorded microsteps with probability
$$
H_s(R)=\left[\sum_{j=0}^{s-1}(K_{OO})^jK_{OV}\mathbf{1}\right]_R.
$$
The expected count is the initial $N_0$, plus these probabilities for all original outside identities, plus contributions from births. A birth at step $j$ is uniform at its birth update, so its probability of visiting by step $s$ is $p+h\sum_{R\in O}H_{s-j}(R)$, multiplied by birth probability $\nu$. Each successful first hit counts once, even after the visitor dies. For observations spaced $N$ microsteps apart, the outside first-hit matrix uses $K^N$ and newborn cohorts must first survive to the next snapshot. This analytic extension has no package API.

## Zero, closed-list and sampling limits

| Case | Finite model or stated approximation |
| --- | --- |
| $t=0$ | The live kernel is the identity. Exit and change are zero. Inertia is one when $m>0$. |
| $\tau=\nu=0$ | The identity kernel persists, and $o_t=1$. The apparent $0/0$ in (S38) has this continuous fixed-$t$ limit for $p>0$. |
| $\tau=0,\ \nu>0$ | A surviving tag stays at its rank. Exit and change equal $1-(1-\nu h)^s$, and inertia equals survival. Expected microstep turnover is $1+\nu t$, also the value of (S38). Farranks `openness_theo` instead returns a constant one whenever $\tau\nu=0$, and its related final-time functions evaluate the formula directly. |
| $\nu=0,\ 0<p<1,\ \tau>0$ | Displacement can change visible membership at any positive lag. Eventually all finite-system identities visit the display, turnover saturates at $1/p$, and the long-run rate is zero. |
| $p=1$ | There is no alive-outside class, and replacement can still generate flux. The paper's closed-list fitted branch additionally sets $\nu=0$. Then flux is zero and turnover is one, while inertia can constrain displacement. |
| $p=0$ | An empty display has no starting rank to average over. The prose after (S27) assigns zero flux by convention. The package requires $N_0\ge1$. |
| $m=0$ | Inertia has an empty denominator. The SI uses the one-based floor split. Farranks uses a zero-based inclusive slice that can leave an empty bottom region for a pair. |

The printed (S44) links (S27) and (S43) by $S^{++}=\beta(1-F)$. Its accompanying prose reverses the open and closed labels at $p=0$ and $p=1$ relative to §S4.1. The displayed formula gives $\beta\to1$ as $p\to0$ at fixed $\tau$, and $\beta=c+(1-c)e^{-\tau}$ at $p=1$. A “large $\tau$” limit beyond one is only a formal extrapolation of that expression. [SI §§S4.1 and S4.7, pp. 13–14 and 27](https://www.nature.com/articles/s41467-022-29256-x) · [Farranks turnover functions](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L292-L346) · [Farranks top/bottom slicing](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L173-L219)

Section S5 estimates $N$ from the distinct identities seen during the observation window. The open fit solves (S27) and the asymptotic turnover rate (S40), giving (S45). For the closed fit, specialize (S43) to $t=1$, $p=1$ and $\nu=0$. Then $\tau=\log[(1-c)/(S^{++}_1-c)]$, the closed case of (S46). The package reports indeterminate fits for unsupported or inadmissible summaries and checks the sensitivity to an integer effective threshold for closed lists. Farranks minimizes an absolute residual over the stated parameter interval and caps a fitted $\tau$ above one. The package includes an optional comparison of the author's bounded solver convention. Fitted parameters describe the null model under these assumptions and this observation window. [SI §§S4.1 and S5, Eqs. (S45)–(S46), pp. 14 and 27–30](https://www.nature.com/articles/s41467-022-29256-x) · [Farranks fitting](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L459-L522) · [Package fitting](../src/temporal_rank/model.py) · [Author solver comparison](../src/temporal_rank/validation.py)

Let $d=\dot o$ be the large-time rate. The algebra of (S45a) gives $\tau(\nu-pd)=\nu(d-\nu)$. With the rescaling from (S47) and main Eq. (5), $\tau_r\nu_r=\nu(d-\nu)/[p(1-p)d^2]$. When $\epsilon=\nu/d-p$ is small compared with both $p$ and $1-p$, the right-hand side $(p+\epsilon)(1-p-\epsilon)/[p(1-p)]$ approaches one. This gives (S48) and main Eq. (6). The finite probabilities of being alive without selection, alive after selection, and replaced are $u^sb^s$, $u^s(1-b^s)$ and $1-u^s$. Their one-interval large-$N$ limits are the three diffusion, long-jump and replacement weights in the article. [Main Eqs. (5)–(6) and Fig. 3](https://barabasi.com/media/I-iguez_et_al-2022-Nature_Communications.pdf#page=4) · [SI §S5.1, Eqs. (S47)–(S48), p. 30](https://www.nature.com/articles/s41467-022-29256-x)

Sampling every $k$-th observation uses exactly $K^{Nk}$ for the finite endpoint law. The SI also gives $q_k\simeq1-(1-q)^k$ for $q=\tau,\nu$, which `model.subsample` implements. Solving the finite survival equality written just before (S53) gives $q_k=N[1-(1-q/N)^k]$, with fixed-$k$, large-$N$ limit $kq$. The two agree to first order for small $q$ at fixed $k$. The survival-matched parameter may exceed one and describes only that survival event. Matrix powers give the full endpoint law. Empirical stride selects observation dates with original-calendar coverage checks. [SI §S5.3, Eqs. (S53a)–(S53b), pp. 35–36](https://www.nature.com/articles/s41467-022-29256-x) · [Farranks empirical sampling](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L220-L260) · [Package model subsampling](../src/temporal_rank/model.py)

## Package crosswalk

| Source scope | Package behavior |
| --- | --- |
| (S1)–(S3), trajectories, change, diversity, displacement and inertia | [Empirical annual analysis](../src/temporal_rank/api.py) and [sampled measures](../src/temporal_rank/measures.py). Positive-only ordering, returned-zero comparisons, outside mass and gap handling are explicit package choices. |
| (S4)–(S11), (S12)–(S16) | [Finite kernel](../src/temporal_rank/model.py) implements the transition by matrix powers. [Finite simulation](../src/temporal_rank/validation.py) generates ranked lists. Exact refers to the finite model evaluated in floating-point arithmetic. The symbolic separation of components is derived above. |
| (S17)–(S22), (S29), (S41) | The package uses finite endpoint displacement and change. PDE, Gaussian displacement, Gaussian out-flux and Gaussian change approximations are covered here and the plotted Gaussian formulas are available in Farranks. |
| (S23)–(S28), (S42)–(S43) | [Finite endpoint observables](../src/temporal_rank/finite.py) give exact sums for the finite kernel. The fitter uses the asymptotic flux and inertia formulas. |
| (S30)–(S40) | Observed and simulated snapshots use distinct identities. Model subsampling evaluates the finite-time turnover approximation and open-list fitting uses its long-time rate. The analytic first-hit extension above has no public API. |
| (S45)–(S48), (S53), SI §S5.2 | [Fitting and subsampling](../src/temporal_rank/model.py) and [finite calibration and bootstrap](../src/temporal_rank/validation.py) are opt-in diagnostics. Farranks maximum-likelihood fitting and SI §S6 heterogeneous dynamics are outside the package's implementation. |

### Evaluate a small system

```python
from temporal_rank.finite import finite_observables

one = finite_observables(n0=1, n=2, tau=1, nu=0, lag=1)
assert one["by_rank"][0]["visible_displacement"] == [0.5]
assert one["by_rank"][0]["alive_outside"] == 0.5
assert one["by_rank"][0]["replacement"] == 0
assert one["mean_flux"] == one["endpoint_exit_mean"] == 0.5
assert one["top_inertia"] is None

full = finite_observables(n0=2, n=2, tau=1, nu=0, c=0.5, lag=2)
assert full["endpoint_exit_mean"] == 0
assert full["by_rank"][0]["position_change"] == 0.5
assert full["top_inertia"] == 0.5
```

Each row starts with an origin rank and a vector of unconditional probabilities of reaching visible ranks alive. Together with its outside-alive and replacement probabilities, each row sums to one up to numerical rounding. The output includes the requested and effective thresholds and the lag in observation intervals. `mean_flux` is returned at lag 1. `endpoint_exit_mean` is available at every lag. The routine forms a dense matrix, so these examples use a small system. [Finite API](../src/temporal_rank/finite.py) · [Independent finite checks](../tests/test_finite.py)
