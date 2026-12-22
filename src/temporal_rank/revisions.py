"""Descriptive stability across two verified Viewer archives, never a sampling CI."""

from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

from .evidence import _CONTEXT, _distance
from .inputs import integer_year
from .viewer import _verify


def _series(snapshot, terms):
    config = snapshot.manifest["config"]
    if not all(t in config["terms"] for t in terms):
        raise ValueError("Each literal term must be declared in both archives")
    series = {t: {} for t in terms}
    labels = {}
    for row in snapshot.rows():
        term = row["key"]
        if row["channel"] == "term" and term in series:
            label = row["label"].split(":")[0]
            if label != term:
                raise ValueError("Require literal, unchanged single-token labels")
            labels[term] = label
            series[term][int(row["year"])] = Decimal(row["fraction"]) if row["fraction"] else None
    if len(labels) != len(terms):
        raise ValueError("Missing term channel")
    return series


def _quantile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[(len(values)*q + 99)//100 - 1]


def _changes(values):
    return [y for y, leader in values.items() if leader and values.get(y-1) and values[y-1] != leader]


def _summary(rows, differences, budget):
    shifts = [Decimal(r["log_ratio_shift"]) for r in rows if r["log_ratio_shift"] is not None]
    before = {r["year"]: r["before_leader"] for r in rows}
    after = {r["year"]: r["after_leader"] for r in rows}
    common = [y for y in before if before[y] and after[y]]
    matched = [y for y in common if y-1 in common]
    below = sum(d <= budget for d in differences) if budget is not None else None
    return dict(start=rows[0]["year"], end=rows[-1]["year"], years=len(rows),
                cell_states=dict(Counter(cell["status"] for r in rows for cell in r["cells"].values())),
                positive_cells=len(differences), within_budget=below,
                fraction_within=below/len(differences) if differences and below is not None else None,
                positive_pair_years=len(shifts),
                median_absolute_log_ratio_shift=_display(_quantile([abs(s) for s in shifts], 50)),
                comparable_leader_years=len(common), disagreements=[y for y in common if before[y] != after[y]],
                comparable_edges=len(matched), before_switches=[y for y in _changes(before) if y in matched],
                after_switches=[y for y in _changes(after) if y in matched])


def _display(x):
    return None if x is None else str(x)


def _leader(levels, terms):
    a, b = levels
    if not a or not b or a == b:
        return None
    return terms[0] if a > b else terms[1]


def compare_editions(before, after, *, terms, split_year, start_year=None, endpoint=None):
    """Calibrate an observed revision budget on early years and check later years.

    Compare two literal terms within one collection. A revision conflates
    coverage, source composition and processing. It is not error against truth.
    """
    from usage_frequency.profiles import EDITIONS

    if (not isinstance(terms, (list, tuple)) or len(terms) != 2
            or not all(isinstance(t, str) and t.isalnum() for t in terms) or terms[0] == terms[1]):
        raise ValueError("Supply exactly two distinct literal words")
    snapshots = [_verify(Path(folder)) for folder in (before, after)]
    if snapshots[0].manifest_sha == snapshots[1].manifest_sha:
        raise ValueError("Identical manifest, no distinct capture to compare")
    cfgs = [s.manifest["config"] for s in snapshots]
    codes = [c["corpus"] for c in cfgs]
    collections = [EDITIONS[c][0] if c in EDITIONS else c for c in codes]
    if len(set(collections)) != 1 or cfgs[0]["control"] != cfgs[1]["control"]:
        raise ValueError("Require the same collection and positive control")
    low = max(c["start_year"] for c in cfgs)
    high = min(c["end_year"] for c in cfgs)
    start = low if start_year is None else integer_year(start_year)
    end = high if endpoint is None else integer_year(endpoint)
    split = integer_year(split_year)
    if not low <= start < split <= end <= high:
        raise ValueError("Require nonempty calibration and holdout within the common calendar")
    old, new = [_series(s, terms) for s in snapshots]
    rows = []
    training, holdout = [], []
    with localcontext(_CONTEXT):
        for year in range(start, end + 1):
            a, b = ([series[t][year] for t in terms] for series in (old, new))
            cells = {}
            for t, x, y in zip(terms, a, b, strict=True):
                delta = None
                if x is None or y is None:
                    status = "missing"
                elif x == 0 or y == 0:
                    status = "both_zero" if x == y else "zero_transition"
                else:
                    status = "positive"
                    delta = abs(y-x)/x
                    (training if year < split else holdout).append(delta)
                cells[t] = dict(before=_display(x), after=_display(y), status=status, relative_change=_display(delta))
            shift = None
            if all(a) and all(b):
                shift = Decimal(_distance(b[0], a[0])["log_ratio"]) - Decimal(_distance(b[1], a[1])["log_ratio"])
            rows.append(dict(year=year, cells=cells, log_ratio_shift=_display(shift),
                             before_leader=_leader(a, terms), after_leader=_leader(b, terms)))
        q95 = _quantile(training, 95)
        cut = split - start
        return dict(method="nearest-rank p95 of absolute change relative to before, positive cells only",
                    scope="repeat" if codes[0] == codes[1] else "edition_contrast",
                    corpus=codes, terms=list(terms), split_year=split,
                    manifest_sha256=[s.manifest_sha for s in snapshots],
                    identical_requests_ledger=snapshots[0].manifest["sha256"]["requests.jsonl"] ==
                                              snapshots[1].manifest["sha256"]["requests.jsonl"],
                    budget=_display(q95), usable_for_stress_test=q95 is not None and q95 < 1,
                    calibration=_summary(rows[:cut], training, q95), holdout=_summary(rows[cut:], holdout, q95),
                    years=rows)
