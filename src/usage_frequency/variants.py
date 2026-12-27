"""Align declared literal count series without imputing unobserved counts."""

from .align import END_YEAR, SOURCE_FIELDS, START_YEAR, _count_observation, _load_observations, text

VARIANT_INPUT_FIELDS = {"canonical_key", "variant_form", "year", "match_count", *SOURCE_FIELDS}
VARIANT_OUTPUT_FIELDS = (
    "group", "variant", "relation", *SOURCE_FIELDS, "year", "observation_status",
    "year_status", "match_count", "volume_count", "group_total_count", "share_numerator",
    "share_denominator", "share_status", "compatible_exclusive_counts",
    "common_corpus_denominator_verified",
)


def _variant_observation(row, allowed):
    if not isinstance(row, dict) or None in row or not VARIANT_INPUT_FIELDS <= row.keys():
        raise ValueError("Each roster row requires group, variant, year, match_count, source, corpus and release")
    group, variant = row["canonical_key"], row["variant_form"]
    if not isinstance(group, str) or not isinstance(variant, str) or variant not in allowed.get(group, ()):
        raise ValueError(f"Undeclared roster group/variant: {(group, variant)!r}")
    source = tuple(text(row[field], field) for field in SOURCE_FIELDS)
    return group, variant, source, _count_observation(row)


def _year_status(statuses, count):
    if count == len(statuses):
        return "complete"
    if count:
        return "partial"
    return "missing" if "missing" in statuses else "unavailable"


def _stratum(identity, group, variants, relation, observations, year, available, compatible):
    source = dict(zip(SOURCE_FIELDS, identity, strict=True))
    cells = [observations.get((year, variant), {}) for variant in variants]
    statuses = [cell.get("observation_status", "missing") if available else "unavailable" for cell in cells]
    counts = [cell["match_count"] for cell in cells if cell.get("match_count") is not None]
    status = _year_status(statuses, len(counts))
    total = sum(counts) if compatible and status == "complete" else None
    share_status = ("uncertified_counts" if not compatible else "incomplete_counts" if total is None
                    else "zero_total" if total == 0 else "exact_within_group")
    return [
        dict(group=group, variant=variant, relation=relation, **source, year=year,
             observation_status=cell_status, year_status=status, match_count=cell.get("match_count"),
             volume_count=cell.get("volume_count"), group_total_count=total,
             share_numerator=cell.get("match_count") if total else None,
             share_denominator=total if total else None, share_status=share_status,
             compatible_exclusive_counts=compatible, common_corpus_denominator_verified=False)
        for variant, cell, cell_status in zip(variants, cells, statuses, strict=True)
    ]


def align_variant_series(rows, *, roster, start_year=START_YEAR, end_year=END_YEAR,
                         assume_compatible_exclusive_counts=False, available_start_year=START_YEAR,
                         available_end_year=END_YEAR, normalization="NFC"):
    """Expand declared candidates within each observed source/corpus/release/group.

    Normalization checks roster collisions while retaining exact raw keys.
    Certification enables exact within-group ratios only on complete counts.
    """
    from temporal_rank.inputs import parse_roster

    if roster is None:
        raise ValueError("Supply a declared candidate roster")
    if type(assume_compatible_exclusive_counts) is not bool:
        raise ValueError("Count compatibility requires a boolean certification")
    for first, last in ((start_year, end_year), (available_start_year, available_end_year)):
        if type(first) is not int or type(last) is not int or not START_YEAR <= first <= last <= END_YEAR:
            raise ValueError(f"Invalid year interval [{first}, {last}]")
    declared, relations = parse_roster(roster, normalization)
    allowed = {group: set(variants) for group, variants in declared.items()}
    index = {}
    for row in rows:
        group, variant, source, cell = _variant_observation(row, allowed)
        year = cell["year"]
        identity = (group, source)
        series = index.setdefault(identity, {})
        slot = (year, variant)
        if slot in series:
            raise ValueError(f"Duplicate observation: {identity}, {slot}")
        if cell["match_count"] is not None and not available_start_year <= year <= available_end_year:
            raise ValueError(f"Count outside declared source availability: {identity}, {slot}")
        series[slot] = cell
    if not index:
        raise ValueError("No source strata supplied")
    return [
        row for group, source in sorted(index)
        for year in range(start_year, end_year + 1)
        for row in _stratum(source, group, declared[group], relations.get(group), index[group, source],
                            year, available_start_year <= year <= available_end_year,
                            assume_compatible_exclusive_counts)
    ]


def align_roster_file(input_path, roster_path, **settings):
    from temporal_rank.sources import read_roster

    rows = _load_observations(input_path, VARIANT_INPUT_FIELDS, lambda row: row)
    return align_variant_series(rows, roster=read_roster(roster_path), **settings)
