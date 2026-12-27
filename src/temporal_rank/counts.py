"""Analyze exact literal keys with verified, order-specific v3 exposures."""

from decimal import Context, Decimal, ROUND_HALF_EVEN
from pathlib import Path

from usage_frequency.v3 import key_order, read_pinned

from .api import analyze
from .inputs import integer_year, parse_roster


def _fraction_context(rows):
    largest = max((row["order_total"] or 0 for row in rows), default=0)
    # For distinct a/b and c/d the distance is at least 1/(b*d).
    # With D digits in the largest denominator this exceeds 10**(-2*D).
    # Three guard digits secure that separation for fractions in [0, 1].
    return Context(prec=2 * len(str(largest)) + 3, rounding=ROUND_HALF_EVEN)


def _rank_input(declared, source, context):
    series = {}
    for row in source["rows"]:
        count = row["match_count"]
        series.setdefault(row["ngram"], []).append(
            (row["year"], None if count is None else
             context.divide(Decimal(count), Decimal(row["order_total"])))
        )
    for group, variants in declared.items():
        for variant in variants:
            for year, frequency in series[variant]:
                yield dict(group=group, year=year, variant=variant, frequency=frequency)


def _add_comparability(report, source):
    order_by_variant = {key: order if source["records"][key] is not None else None
                        for key, order in source["targets"].items()}
    incomplete = {row["ngram"] for row in source["rows"] if not row["order_total"]}
    for group in report["groups"]:
        orders = {variant: order_by_variant[variant] for variant in group["variants"]}
        known = set(orders.values()) - {None}
        if len(known) > 1:
            status = "mismatch"
        elif None in orders.values() or incomplete.intersection(orders):
            status = "unknown"
        else:
            status = "verified"
        group["comparability"] = dict(status=status, basis="pinned_v3_order_totals", orders=orders)


def analyze_v3(manifest, *, corpus, release, roster, start_year, endpoint, normalization="NFC",
               shard_dir=None, totals_dir=None, timeout_seconds=300, require_common_denominator=False,
               **dynamics):
    """Rank literal keys using integer counts from one pinned local snapshot.

    A verified common order certifies in-snapshot denominator compatibility.
    It conveys neither independent sampling nor exclusive occurrence categories.
    Missing keys or years retain their evidence states and never become zero.
    """
    declared, relations = parse_roster(roster, normalization)
    if not declared:
        raise ValueError("A declared roster is required for pinned v3 analysis")
    start, end = integer_year(start_year), integer_year(endpoint)
    if not 0 <= start <= end <= 9999:
        raise ValueError("Invalid year interval")
    if not isinstance(corpus, str) or not corpus.strip() or not isinstance(release, str) or not release.strip():
        raise ValueError("Corpus and release labels are required")
    if type(timeout_seconds) not in (int, float) or not 0 < timeout_seconds <= 86_400:
        raise ValueError("Timeout must be in (0, 86400] seconds")
    if type(require_common_denominator) is not bool:
        raise ValueError("require_common_denominator must be bool")
    targets = {variant: key_order(variant) for variants in declared.values() for variant in variants}
    declaration = dict(corpus=corpus, release=release)
    source = read_pinned(Path(manifest), targets, years=range(start, end + 1),
                         shard_dir=Path(shard_dir) if shard_dir is not None else None,
                         totals_dir=Path(totals_dir) if totals_dir is not None else None,
                         timeout_seconds=timeout_seconds, source=declaration, include_rates=False)
    context = _fraction_context(source["rows"])
    selected = {group: dict(variants=variants, relation=relations[group]) if group in relations else variants
                for group, variants in declared.items()}
    report = analyze(_rank_input(declared, source, context), roster=selected, normalization=normalization,
                     start_year=start, endpoint=end, **dynamics)
    _add_comparability(report, source)
    report["count_source"] = dict(
        source, **declaration, schema="pinned-rank-counts/1", backend="google_books_v3_compact",
        years=[start, end], fraction_precision=context.prec,
        scope="exact literal keys within one supplied pinned snapshot",
    )
    if require_common_denominator:
        from .sources import require_comparable

        require_comparable(report)
    return report
