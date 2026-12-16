# Inference in the displacement–replacement model

Iñiguez, Pineda, Gershenson and Barabási fit two model probabilities to the measured movement of ranked lists. This guide derives the inference in Supplementary Information (SI) §§S5–S6, starting with Eq. (S44), and distinguishes the paper’s formulas, the pinned author code and this package’s implementation. Equation (S53b) is the final numbered equation. Section S6 proposes an interpretation of unequal rank timescales. [Dynamics of ranking, Nature Communications 13, 1646 (2022), DOI 10.1038/s41467-022-29256-x](https://www.nature.com/articles/s41467-022-29256-x)

## Observations and model parameters

Let $T\ge2$ be the number of equally spaced snapshots, $N_0$ the number of entries in each list, $L_i$ the set of entries in snapshot $i$, and $N_i=|\bigcup_{j=0}^i L_j|$ the number of distinct entries observed so far. For lag one, the empirical quantities used in the fit are

$$
F=\frac{\sum_{i=1}^{T-1}|L_i\setminus L_{i-1}|}{(T-1)N_0},
\qquad o_i=\frac{N_i}{N_0},
\qquad \dot o=\frac{o_{T-1}-1}{T-1}.
$$

Let $A_i$ be the top $m=\lfloor cN_0\rfloor$ entries for a threshold $0<c<1$. Inertia $S^{++}$ is $\sum_{i=1}^{T-1}|A_i\cap A_{i-1}|/((T-1)m)$ when $m>0$. Each first appearance after the initial snapshot contributes to an entry event, but a returning element can enter without increasing the distinct count. This gives the empirical constraint $0\le\dot o\le F\le1$ on complete lists.

The generator has $N$ slots and observes the top $N_0$, with $p=N_0/N$. In each of the $N$ microsteps per snapshot interval, an element moves from a uniformly chosen rank to a uniformly chosen rank with probability $\tau$. Independently, with probability $\nu$, a uniformly chosen rank receives a new identity. Both probabilities lie in $[0,1]$. The empirical open-list fit sets $N=N_{T-1}$ as a proxy. The simulation calibration below distinguishes the generator’s fixed $N$ from the observed distinct count. [SI §§S1, S3.2, S3.4, S3.6, S4.1 and S5](https://www.nature.com/articles/s41467-022-29256-x)

## From flux and inertia to the inverse

The large-system approximations S27 and S43 at lag one, and S40 for long-run turnover, are

$$
\begin{aligned}
1-F&=e^{-\nu}[p+(1-p)e^{-\tau}],\\
S^{++}&=e^{-\nu}[cp+(1-cp)e^{-\tau}],\\
\dot o&=\frac{\nu(\nu+\tau)}{\nu+p\tau}.
\end{aligned}
$$

The first two formulas combine survival with a mixture of broad jumps and local retention. Their ratio cancels $e^{-\nu}$ and yields S44,

$$
S^{++}=\beta(1-F),\qquad
\beta=\frac{cp+(1-cp)e^{-\tau}}{p+(1-p)e^{-\tau}}.
$$

At fixed $p,c,\tau$, $\beta$ is the slope against $1-F$. Its model limits follow from the equation. At $p\to0$ it tends to 1. At $p=1$ it equals $c+(1-c)e^{-\tau}$ and formally tends to $c$ as $\tau$ grows beyond the model’s unit-probability bound. Within $0\le\tau\le1$, its minimum at $p=1$ is $c+(1-c)e^{-1}$. The sentence immediately following S44 reverses the words *open* and *closed* for these two limits. Section S5 correctly sets $p=1$ for a closed list. [SI printed pp. 27–28, Eqs. (S43)–(S45)](https://www.nature.com/articles/s41467-022-29256-x)

### Open lists

For $0<p<1$, $\dot o>0$ and $F<1$, solve S40 for $\tau$ and S27 for $\nu$ to obtain S45a–b,

$$
\tau = \frac{\nu(\dot o-\nu)}{\nu-p\dot o},
\qquad
\nu = \log\frac{p+(1-p)e^{-\tau}}{1-F}.
$$

A strictly positive finite $\tau$ requires $p\dot o<\nu<\dot o$. The $\tau=0$ boundary has $\nu=\dot o$ and $F=1-e^{-\dot o}$. For $\dot o>0$, the pole at $\nu=p\dot o$ is outside the finite fit. At $\dot o=0$, S45a ceases to be an inverse. A generator with $\nu=0$ can still exchange members across a truncated list boundary through movement, but a complete finite open observation has $\dot o>0$ by definition.

Figure S16 shows why a crossing on the other side of the pole cannot be accepted. A second formulation avoids the pole. With $d=\tau-\dot o$, solve the quadratic $\nu^2+d\nu-p\dot o\,\tau=0$ for its positive root,

$$
\nu(\tau)=\frac{\sqrt{d^2+4p\dot o\,\tau}-d}{2}.
$$

For $d\ge0$, rationalizing the numerator avoids subtraction of nearly equal terms. One can then bracket the solution to $F_{\rm model}(p,\tau,\nu(\tau))=F$ on the permitted interval $[0,1]$. Admissible data can fall outside the model’s flux range. For example, $\dot o\le F$ is an empirical requirement, while the model’s zero-displacement boundary gives $1-e^{-\dot o}<\dot o$.

The flux is strictly increasing for $0<\tau\le1$ on this branch when $0<\dot o\le1$. To see this, put $y=\nu/\dot o$ and $z=(y-p)/(1-p)$. S45a becomes $\tau/\dot o=(1-p)(1-z)+p(z^{-1}-1)\le z^{-1}-1$, so $z\le(1+\tau/\dot o)^{-1}<e^{-\tau/2}$ for $0<\tau\le1$. The last inequality follows from $\log(1+\tau)>\tau/2$ on this interval. Differentiation gives $-\nu'=(y-p)^2/[(y-p)^2+p(1-p)]$. Substitution in the derivative of S27 shows that it is positive exactly when $z<e^{-\tau/2}$. Thus there is at most one root in the bracket. This proof concerns the asymptotic moment system on the unit-probability interval. [SI §S5, Eqs. (S27), (S40), (S45) and Fig. S16](https://www.nature.com/articles/s41467-022-29256-x)

### Closed lists

With $N=N_0$, $p=1$, $\nu=0$, both $F$ and $\dot o$ vanish and carry no information about $\tau$. The S43/S44 limit gives $S^{++}=c+(1-c)e^{-\tau}$. Hence S46 is

$$
\tau=\log\frac{1-c}{S^{++}-c}.
$$

The logarithm requires $S^{++}>c$. The probability constraint is stronger, $c+(1-c)e^{-1}\le S^{++}\le1$, with $\tau=0$ at $S^{++}=1$ and $\tau=1$ at the lower endpoint. The continuous expression uses $c$, while observed inertia uses the integer subset. When $m>0$, repeating the inversion at $m/N_0$ gives a useful threshold sensitivity. An empty top subset supplies no measured inertia. [SI §S5, Table S2 and Eq. (S46)](https://www.nature.com/articles/s41467-022-29256-x)

## Rescaling and probability regimes

S47 defines $\tau_r=\tau/[p(1-p)\dot o]$ and $\nu_r=(\nu-p\dot o)/\dot o$. The algebra of S45a gives an exact identity within the approximate moment system,

$$
\tau_r\nu_r=\frac{y(1-y)}{p(1-p)},\qquad y=\nu/\dot o.
$$

For $y=p+\epsilon$ the product equals $1+[(1-2p)\epsilon-\epsilon^2]/[p(1-p)]$. This makes the S48 approximation $\tau_r\nu_r\simeq1$ transparent. The relevant condition is that the displacement from $y=p$ be small on the normalized scale, especially when $p$ approaches an endpoint. A small absolute $\nu$ alone does not ensure this. S52 measures the signed relative deviation $\tau_r\nu_r-1$ from the hyperbola along either axis, for positive rescaled parameters. It is neither a geometric perpendicular distance nor an independent validation of the fitted moments. [SI §§S5.1–S5.2, Eqs. (S47)–(S48), (S52) and Fig. S20](https://www.nature.com/articles/s41467-022-29256-x)

In S49–S51 the probabilities of surviving and having at least one direct move, surviving without a direct move, and being replaced are respectively

$$
W_{\rm L}=e^{-\nu}(1-e^{-\tau}),\qquad
W_{\rm D}=e^{-\nu-\tau},\qquad
W_{\rm R}=1-e^{-\nu}.
$$

They sum to one. Direct selection can leave an element at its initial rank, and the no-direct-move category includes remaining stationary as well as being shifted by neighbors. Lévy and diffusion weights are equal at $\tau=\log 2$. Replacement ties the larger survival class at $\nu=\log[1+\max(e^{-\tau},1-e^{-\tau})]$. The authors report Lévy-dominant and diffusion-dominant empirical examples, while the replacement-dominant region is a model prediction in this comparison. [SI §S5.1, Eqs. (S49)–(S51), Fig. S17 and main Fig. 3](https://www.nature.com/articles/s41467-022-29256-x)

## Finite simulation, calibration and uncertainty

The author’s simulator keeps $N$ slots, applies independent move and replacement draws within each microstep, records the first $N_0$ identities at each observation, and assigns a fresh identifier at replacement. One interval is $N$ microsteps. A tagged surviving element has finite one-step survival factor $1-\nu/N$. Conditional on survival, the transition includes a direct uniformly chosen relocation with each destination mass $\tau/N^2$, a no-displacement contribution $1-\tau$ to the same rank, and neighbor shifts caused by moving a different element. For starting one-based rank $r$, the remaining numerator coefficients (in units of $\tau/N^2$) for destinations $r-1,r,r+1$ are

$$
(r-1)(N-r+1),\qquad (r-1)^2+(N-r)^2,\qquad r(N-r)
$$

with out-of-range destinations omitted. Multiplying by the survival factor and powering this substochastic kernel to $N\ell$ gives the exact finite marginal at lag $\ell$ observations. Summing the entries from top origins to top destinations and dividing by the number of top origins gives expected finite inertia. The kernel tracks one tagged identity. Trajectory simulation is needed for joint list statistics and their sampling distributions. [SI §§S4.1–S4.3, Eqs. (S4)–(S7) and pinned Farranks `null_model`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L24-L89)

Section S5.2 calibrates the generator’s $N_{\rm sim}$ with $N_0,T,\hat\tau,\hat\nu$ held fixed. Candidate sizes minimize $|N_{T-1}-\mathbb{E}N_{T-1,\rm sim}|$, approximating the expectation with full-trajectory simulations. Holding the chosen size fixed, the authors simulate again, measure $p_{\rm sim}$, flux, turnover and inertia, then fit every replicate using the same moment inversion. This is a parametric bootstrap. Figures S18–S20 compare fitted parameters, observed summaries and the rescaled-curve residual with these replicate distributions. The rescaling in each replicate uses its own $p_{\rm sim}$ and $\dot o_{\rm sim}$. The authors use 30–2,500 realizations per system in these comparisons and report small displacement biases for several lists, especially with smaller distinct counts or shorter series. Calibrating on distinct count shares information with the turnover rate, since the two are algebraically linked at fixed $T,N_0$. Open-list inertia is a separate comparison because it does not enter S45. [SI §S5.2, Figs. S18–S20 and pinned Farranks `estimate_params_size`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L523-L549)

The SI also discusses numerical likelihood fits using tenure and displacement distributions. Farranks includes an alternative fit that uses observed displacements and survival summaries. The authors report lower aggregate-measure squared error from the moment method for most of their datasets. This comparison concerns those aggregate diagnostics, not a proof of likelihood equivalence or mechanism identification. [SI §S5.2, printed pp. 34–35 and pinned Farranks `estimate_params_MLE`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L551-L612)

The opt-in validation module exposes `simulate`, `calibrate` and `bootstrap`. Calibration evaluates an explicit candidate grid and resolves equal distances toward the smaller candidate. Bootstrap tabulates failed refits by reason and reports percentile summaries for the valid refits. These summaries describe the model under the chosen parameters, seed and observation setup. The package also exposes `author_solver` to compare the bounded objective. It reports the equation residual separately from optimizer convergence. The main fit invokes none of these validation functions. [Package validation implementation](../src/temporal_rank/validation.py)

## Two meanings of subsampling

**Empirical thinning and refitting.** Keep snapshots at indices $jk$ for $j=0,\ldots,T_{\rm eff}-1$, where $T_{\rm eff}=1+\lfloor(T-1)/k\rfloor=\lceil T/k\rceil$. Recompute distinct count, $p_k$, flux, turnover and inertia from the retained snapshots, then refit. An identity seen only between retained snapshots disappears from this calculation. The observed distinct count therefore cannot increase and $p_k\ge p$ at fixed $N_0$. The paper reports that many datasets move toward the diffusion side of the rescaled plot, with exceptions. The replacement rate per elapsed time, $\hat\nu_k/(k\ell_{\rm obs})$ for original spacing $\ell_{\rm obs}$, is an empirical comparison rather than a conservation law. [SI §S5.3, Fig. S22 and pinned Farranks `get_samp_props`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L220-L258)

**Analytical approximation.** The printed S53a–b use $x_k=1-(1-x)^k$ for $x=\tau$ or $\nu$. This is the exact probability of at least one success in $k$ independent Bernoulli trials of probability $x$. It is a first-order $kx$ approximation for small $kx$. The survival-matching argument in the SI instead gives the exact expression $x_k=N[1-(1-x/N)^k]$ if the coarse interval is forced into $N$ microsteps with the same per-element hazard. This expression tends to $kx$ for fixed $k$ as $N\to\infty$ and may exceed the allowed per-microstep probability. An exact $k$-lag finite transition retains all $kN$ original microsteps. It need not be represented by a new pair of unit-interval probabilities. [SI §S5.3, Eq. (S53), Fig. S21](https://www.nature.com/articles/s41467-022-29256-x)

The analytical predictions substitute the S53 parameters in S27, S38 and S43 at fixed $p$. For S38, write $a=\nu+p\tau$ and $t$ for the elapsed number of snapshot intervals,

$$
o_t\simeq(1+\nu t)\left[1+\frac{(1-p)\tau}{a}(1-e^{-at})\right],
$$

with $o_t=1$ at $a=0$. This form follows by collecting the exponential terms of the printed S38. The corresponding finite-window mean rate is $(o_t-1)/t$ for $t>0$. It differs from the long-run rate used in S45. The effective one-step inertia in this analytical prediction still uses lag one on the thinned time grid. [SI §§S4.5, S5.3, Eqs. (S27), (S38), (S43) and (S53)](https://www.nature.com/articles/s41467-022-29256-x)

## Source and implementation crosswalk

| Operation | Paper and author implementation | Package |
| --- | --- | --- |
| Open moment fit | S45 and Fig. S16. Farranks `estimate_params_all` bounded-minimizes the absolute S45b residual on $[p\dot o,\dot o]$ with S45a substituted. The optimizer’s convergence alone does not certify an equation root. | `fit_model` and `_open_fit` in [model.py](../src/temporal_rank/model.py) invert S40 for $\nu(\tau)$, bracket against S27, and report indeterminate for infeasible inputs. |
| Closed moment fit | S46 at $c=0.5$ in Table S2. Farranks `get_succ_props` includes the zero-based index $\lfloor cN_0\rfloor$ in the top slice. The estimator caps $\tau>1$ at 1. | `fit_model` uses S46 and reports an effective-threshold sensitivity. It exposes out-of-domain fits. `from_group` requires complete consecutive ranked snapshots and bases observed inertia on the one-based top count $m$. |
| Rescaling and interpretation | S47–S52, main Fig. 3, SI Figs. S17–S20. | `fit_model` reports the weights, dominant weight or tie, and the signed hyperbola residual for an open fit. |
| Finite kernel | Eqs. (S4)–(S7). Farranks `null_model` generates trajectories. | `finite_transition` returns the finite tagged-rank subtransition matrix up to floating-point arithmetic. It powers the stochastic motion kernel and applies the replacement survival factor once. [Finite endpoint observables](../src/temporal_rank/finite.py) expose the corresponding finite flux and inertia. |
| Observation spacing | `get_samp_props` thins the original series and refits. The printed S53 shortcut instead predicts at fixed $p$. Farranks `openness_theo` returns an all-ones series when either mechanism alone is zero, even in cases where S38 predicts growth. | `subsample` evaluates the printed shortcut and the S38 single-mechanism limits. It does not thin observations or recompute a dataset’s distinct count. |

The author-code comparisons refer to [Farranks commit `9b661fb269b52a381bc47662d0f573bbdafe011c`](https://github.com/iniguezg/Farranks/tree/9b661fb269b52a381bc47662d0f573bbdafe011c), especially [`estimate_params_all`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L459-L522), [`openness_theo`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/model_misc.py#L292-L311), and [`get_succ_props`](https://github.com/iniguezg/Farranks/blob/9b661fb269b52a381bc47662d0f573bbdafe011c/props_misc.py#L173-L216).

In an existing bounded replay, the English author fit at full-precision inputs returned $\tau=0.1565587680$ with flux residual $-0.0004482492$. Solving the stated equations gave $\tau=0.1571735191$ and a flux residual below $10^{-15}$ in magnitude. The discrepancy exceeded the replay’s $0.0005$ tolerance for $\tau$. The same replay recovered the closed Cities (GB) fit at $\tau=0.1015032303$. Separate two- and three-item threshold fixtures showed that the pinned author code can divide by zero for a pair and can give a different top-inertia value for a triple. Those fixtures diagnose measurement conventions and solver behavior, not empirical disagreement between two ranking datasets. [Package model regression tests](../tests/test_model.py)

A finite three-slot check illustrates why even a faithful inversion can mislead. For a closed panel with $T=135$ and a three-slot generator at $\tau=0.29267$, the finite kernel gives expected one-step top inertia $0.68593$. The nominal S43 value using $c=0.5$ is $0.87313$. In a prior 1,000-trajectory simulation, 463 S46 refits fell outside the probability interval. The mean fitted $\tau$ among valid refits was $0.84553$. This conditional estimate and the failure count describe that small-model diagnostic. Changing the discrete threshold, calibration method or list size changes the comparison. [SI §§S4.7–S5.2](https://www.nature.com/articles/s41467-022-29256-x)

## Interpretation and limits

A closed two- or three-form spelling menu can change ranks while showing exactly zero full-menu membership flux. A positive flux in a truncated menu can arise when previously seen identities return. The distinction matters before attributing identity movement to replacement. Rank observations alone cannot identify mechanisms of corpus change, and sparse, tied or incomplete snapshots do not provide the gap-free measurements used by this model.

SI §S6 proposes that slow movement among high ranks could preserve functions while faster movement lower down permits adaptation. The paper presents this as a hypothesis. The fitted moments and simulations concern rank dynamics, with neither fitness measurements nor an experimental test of the proposed evolutionary advantage. [SI §S6 and main Discussion](https://www.nature.com/articles/s41467-022-29256-x)
