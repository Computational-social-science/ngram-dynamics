"""Descriptive stability across two verified Viewer archives, never a sampling CI."""

from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

from .evidence import _CONTEXT, _distance
from .inputs import integer_year
from .viewer import _verify


def _literal_map(config, terms, *, single_word=False):
    from usage_frequency.profiles import from_config, literal_label

    profile = from_config(config)
    labels = {term: literal_label(term, profile, single_word=single_word) for term in terms}
    if len(set(labels.values())) != len(terms):
        raise ValueError("Require distinct literal Viewer labels")
    return labels


def _registered_labels(config, labels):
    from usage_frequency.profiles import EDITIONS

    edition = EDITIONS.get(config["corpus"])
    suffix = ":" + edition[1] if edition else ""
    return {label + suffix: term for term, label in labels.items()}


def _series(snapshot, terms):
    from usage_frequency.profiles import from_config

    config = snapshot.manifest["config"]
    profile = from_config(config)
    by_label = _registered_labels(config, _literal_map(config, terms))
    series = {term: {} for term in terms}
    keys = {}
    for row in snapshot.rows():
        if row["channel"] != "term" or row["label"] not in by_label:
            continue
        term = by_label[row["label"]]
        key = row["key"]
        if (not profile and key != term) or keys.setdefault(term, key) != key:
            raise ValueError("Require unique registered literal term labels")
        series[term][int(row["year"])] = Decimal(row["fraction"]) if row["fraction"] else None
    if len(keys) != len(terms):
        raise ValueError("Each literal term must be declared in both archives")
    return series


def _paired_series(snapshots, configs, terms):
    before_labels, after_labels = [_literal_map(config, terms, single_word=True) for config in configs]
    if before_labels != after_labels:
        raise ValueError("Literal terms must share the same registered Viewer labels across captures")
    series, sources = [], []
    for snapshot, config in zip(snapshots, configs, strict=True):
        series.append(_series(snapshot, terms))
        registered = _registered_labels(config, before_labels)
        by_source_label = snapshot.acquisition.get("response_sources_by_label", {})
        sources.append({term: by_source_label.get(label, []) for label, term in registered.items()})
    return series, sources


def _revision_scope(snapshots, codes, old_sources, new_sources):
    before, after = snapshots
    identical_ledger = (before.manifest["sha256"]["requests.jsonl"] ==
                        after.manifest["sha256"]["requests.jsonl"])
    before_source = before.acquisition.get("source_requests_sha256")
    same_sources = before_source is not None and before_source == after.acquisition.get("source_requests_sha256")
    shared, unknown = [], []
    for term, old in old_sources.items():
        new = new_sources[term]
        if not old or not new:
            unknown.append(term)
        elif not set(old).isdisjoint(new):
            shared.append(term)
    if identical_ledger or same_sources or len(shared) == len(old_sources):
        scope = "replay_only"
    elif shared:
        scope = "selected_response_overlap"
    elif unknown:
        scope = "selected_response_unknown"
    else:
        scope = "repeat" if codes[0] == codes[1] else "edition_contrast"
    return dict(scope=scope, identical_requests_ledger=identical_ledger, same_source_requests=same_sources,
                selected_response_lineage=dict(shared_terms=shared, unknown_terms=unknown))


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
    coverage, source composition and processing. Distinct verified requests
    can support a descriptive budget without establishing independence.
    Reused or unknown response lineage for a selected term withholds the budget.
    """
    from usage_frequency.profiles import EDITIONS, control_label, from_config

    if (not isinstance(terms, (list, tuple)) or len(terms) != 2
            or not all(isinstance(t, str) for t in terms) or terms[0] == terms[1]):
        raise ValueError("Supply exactly two distinct literal words")
    snapshots = [_verify(Path(folder)) for folder in (before, after)]
    if snapshots[0].manifest_sha == snapshots[1].manifest_sha:
        raise ValueError("Identical manifest, no distinct capture to compare")
    cfgs = [s.manifest["config"] for s in snapshots]
    codes = [c["corpus"] for c in cfgs]
    collections = [EDITIONS[c][0] if c in EDITIONS else c for c in codes]
    controls = [control_label(c["control"], from_config(c)) for c in cfgs]
    if len(set(collections)) != 1 or controls[0] != controls[1]:
        raise ValueError("Require the same collection and positive control")
    low = max(c["start_year"] for c in cfgs)
    high = min(c["end_year"] for c in cfgs)
    start = low if start_year is None else integer_year(start_year)
    end = high if endpoint is None else integer_year(endpoint)
    split = integer_year(split_year)
    if not low <= start < split <= end <= high:
        raise ValueError("Require nonempty calibration and holdout within the common calendar")
    (old, new), (old_sources, new_sources) = _paired_series(snapshots, cfgs, terms)
    lineage = _revision_scope(snapshots, codes, old_sources, new_sources)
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
        q95 = _quantile(training, 95) if lineage["scope"] in ("repeat", "edition_contrast") else None
        cut = split - start
        return dict(method="nearest-rank p95 of absolute change relative to before, positive cells only",
                    **lineage,
                    corpus=codes, terms=list(terms), split_year=split,
                    manifest_sha256=[s.manifest_sha for s in snapshots],
                    budget=_display(q95), usable_for_stress_test=q95 is not None and q95 < 1,
                    calibration=_summary(rows[:cut], training, q95), holdout=_summary(rows[cut:], holdout, q95),
                    years=rows)
