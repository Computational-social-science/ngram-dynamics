"""Align closed, hyphenated and open annual count series without imputing zeros."""
import argparse
import csv
import json
from pathlib import Path
import re

START_YEAR = 1800
END_YEAR = 2022
VARIANT_TYPES = ("closed", "hyphenated", "open")
SOURCE_FIELDS = ("source", "corpus", "release")
INPUT_FIELDS = ("canonical_key", "variant_form", "variant_type", "year", "match_count",
                "volume_count", *SOURCE_FIELDS, "observation_status")
REQUIRED_FIELDS = {"canonical_key", "variant_form", "variant_type", "year", "match_count", "source"}
OUTPUT_FIELDS = (
    "canonical_key", "year", *SOURCE_FIELDS, "year_status",
    *(f"{variant}_{field}" for variant in VARIANT_TYPES
      for field in ("form", "status", "count", "vol", "share")),
    "total_count", "active_variant_count", "active_variant_count_lower",
    "active_variant_count_upper", "compatible_exclusive_counts",
)


def integer(value, field):
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        return int(value)
    raise ValueError(f"{field} requires a nonnegative integer count, got {value!r}")


def optional_count(value, field):
    return None if value in (None, "") else integer(value, field)


def text(value, field, optional=False):
    if optional and value in (None, ""):
        return ""
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError(f"Invalid {field}: {value!r}")
    return value


def spelling_parts(key, variant, form):
    if any(char.isspace() for char in key) or "-" in key:
        raise ValueError(f"Canonical key must be collapsed: {key!r}")
    if variant == "closed":
        if form != key:
            raise ValueError(f"Mismatched closed spelling for {key!r}: {form!r}")
        return None
    separator = "-" if variant == "hyphenated" else " "
    parts = form.split(separator)
    if len(parts) != 2 or any(not part for part in parts) or "".join(parts) != key:
        raise ValueError(f"Mismatched {variant} spelling for {key!r}: {form!r}")
    return tuple(parts)


def observation(row):
    if not isinstance(row, dict) or None in row or not REQUIRED_FIELDS <= row.keys():
        raise ValueError("Each row requires the family, spelling, type, year, match_count and source")
    key = text(row["canonical_key"], "canonical_key")
    form = text(row["variant_form"], "variant_form")
    variant = row["variant_type"]
    if variant not in VARIANT_TYPES:
        raise ValueError(f"Unknown variant_type: {variant!r}")
    spelling_parts(key, variant, form)
    cell = _count_observation(row)
    source = {field: text(row.get(field), field, field != "source") for field in SOURCE_FIELDS}
    return {"canonical_key": key, "variant_form": form, "variant_type": variant, **cell, **source}


def _count_observation(row):
    year = integer(row["year"], "year")
    if not START_YEAR <= year <= END_YEAR:
        raise ValueError(f"Year {year} outside {START_YEAR}–{END_YEAR}")
    count = optional_count(row["match_count"], "match_count")
    volume = optional_count(row.get("volume_count"), "volume_count")
    status = row.get("observation_status")
    if status is None or (isinstance(status, str) and status == ""):
        status = "missing" if count is None else "explicit_zero" if count == 0 else "observed"
    consistent = {
        "observed": count is not None and count > 0,
        "explicit_zero": count == 0,
        "missing": count is None and volume is None,
        "unavailable": count is None and volume is None,
    }
    if not isinstance(status, str) or status not in consistent or not consistent[status]:
        raise ValueError(f"Inconsistent observation_status and counts: {status!r}")
    if volume is not None and volume > count:
        raise ValueError("volume_count exceeds match_count")
    return dict(year=year, match_count=count, volume_count=volume, observation_status=status)


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON field")
    return obj


def csv_records(reader):
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"CSV row {reader.line_num} has an unexpected field count")
        yield row


def load_observations(input_path):
    """Read typed annual observations and reject malformed CSV or JSONL."""
    return _load_observations(input_path, REQUIRED_FIELDS, observation)


def _load_observations(input_path, required_fields, observer):
    input_path = Path(input_path)
    suffix = input_path.suffix.lower()
    with input_path.open(encoding="utf-8-sig", newline="") as stream:
        if suffix == ".csv":
            reader = csv.DictReader(stream, strict=True)
            names = reader.fieldnames or []
            if len(names) != len(set(names)) or not required_fields <= set(names):
                raise ValueError("CSV needs unique headers and all required fields")
            rows = csv_records(reader)
        elif suffix == ".jsonl":
            rows = (json.loads(line, object_pairs_hook=unique_object) for line in stream if line.strip())
        else:
            raise ValueError(f"Unsupported input format: {suffix}. Use CSV or JSONL.")
        return [observer(row) for row in rows]


def align_trivariant_series(rows, start_year=START_YEAR, end_year=END_YEAR, *,
                           assume_compatible_exclusive_counts=False,
                           available_start_year=START_YEAR, available_end_year=END_YEAR):
    """Align each source, corpus, release and family to the requested year grid."""
    if type(assume_compatible_exclusive_counts) is not bool:
        raise ValueError("Count compatibility requires a boolean certification")
    for first, last in ((start_year, end_year), (available_start_year, available_end_year)):
        if type(first) is not int or type(last) is not int or not START_YEAR <= first <= last <= END_YEAR:
            raise ValueError(f"Invalid year interval [{first}, {last}]")
    indexed, forms, cuts = {}, {}, {}
    groups = set()
    for row in map(observation, rows):
        group = (*[row[f] for f in SOURCE_FIELDS], row["canonical_key"])
        variant, year = row["variant_type"], row["year"]
        form, status = row["variant_form"], row["observation_status"]
        groups.add(group)
        slot = (group, year, variant)
        if slot in indexed:
            raise ValueError(f"Duplicate observation: {slot}")
        if not available_start_year <= year <= available_end_year and status in {"observed", "explicit_zero"}:
            raise ValueError(f"Count outside declared source availability: {slot}")
        indexed[slot] = row
        if forms.setdefault((group, variant), form) != form:
            raise ValueError(f"Conflicting literal spelling: {group}, {variant}")
        parts = spelling_parts(row["canonical_key"], variant, form)
        if parts is not None and cuts.setdefault(group, parts) != parts:
            raise ValueError(f"Open and hyphenated spellings split at different positions: {group}")
    return [
        align_year(group, year, indexed, forms,
                   available_start_year <= year <= available_end_year,
                   assume_compatible_exclusive_counts)
        for group in sorted(groups)
        for year in range(start_year, end_year + 1)
    ]


def align_year(group, year, indexed, forms, available, compatible):
    output = {"canonical_key": group[-1], "year": year,
              **dict(zip(SOURCE_FIELDS, group[:-1], strict=True))}
    counts, statuses = {}, []
    for variant in VARIANT_TYPES:
        row = indexed.get((group, year, variant), {})
        counts[variant] = row.get("match_count")
        status = row.get("observation_status", "missing") if available else "unavailable"
        statuses.append(status)
        output.update({
            f"{variant}_form": forms.get((group, variant)),
            f"{variant}_status": status,
            f"{variant}_count": counts[variant],
            f"{variant}_vol": row.get("volume_count"),
        })
    observed = [count for count in counts.values() if count is not None]
    complete = len(observed) == len(VARIANT_TYPES)
    lower = sum(count > 0 for count in observed)
    total = sum(observed) if complete and compatible else None
    if complete:
        year_status = "complete"
    elif observed:
        year_status = "partial"
    elif statuses == ["unavailable"] * len(VARIANT_TYPES):
        year_status = "unavailable"
    elif "missing" in statuses:
        year_status = "missing"
    else:
        raise RuntimeError("Unexpected year status")
    output.update(
        year_status=year_status,
        total_count=total,
        active_variant_count=lower if complete else None,
        active_variant_count_lower=lower,
        active_variant_count_upper=lower + len(VARIANT_TYPES) - len(observed),
        compatible_exclusive_counts=int(compatible),
    )
    for variant in VARIANT_TYPES:
        # These are ratios of certified counts. Keep display rounding out of the data.
        share = counts[variant] / total if total else None
        if share == 0 and counts[variant]:
            raise ValueError("Positive count share is smaller than the floating-point range")
        output[f"{variant}_share"] = share
    return output


def write_csv(rows, path, fields):
    with Path(path).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_aligned_csv(aligned_rows, out_path):
    write_csv(aligned_rows, out_path, OUTPUT_FIELDS)


def create_sample_data(sample_path):
    forms = ("filmmaker", "film-maker", "film maker")
    sample = [
        {
            "canonical_key": "filmmaker", "variant_form": form, "variant_type": variant,
            "year": year, "match_count": count, "volume_count": volume,
            "source": "synthetic-filmmaker-example",
        }
        for year, counts, volumes in [(1950, (12, 85, 18), (10, 64, 15)),
                                      (2022, (4820, 94, 110), (2910, 81, 92))]
        for form, variant, count, volume in zip(forms, VARIANT_TYPES, counts, volumes, strict=True)
    ]
    write_csv(sample, sample_path, INPUT_FIELDS)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="usage-frequency align", description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write-sample", type=Path, help="Write the synthetic filmmaker example")
    mode.add_argument("--input", type=Path, help="Source-identified annual count CSV or JSONL")
    parser.add_argument("--roster", type=Path, help="Declared candidate roster JSON for long-form count alignment")
    parser.add_argument("--output-csv", type=Path)
    parser.add_argument("--start-year", type=int)
    parser.add_argument("--end-year", type=int)
    parser.add_argument("--available-start-year", type=int,
                        help="First year covered by every supplied source")
    parser.add_argument("--available-end-year", type=int,
                        help="Last year covered by every supplied source")
    parser.add_argument("--assume-compatible-exclusive-counts", action="store_true",
                        help="Certify that candidate match counts share a universe and do not overlap")
    args = parser.parse_args(argv)
    try:
        if args.write_sample is not None:
            if (any(value is not None for key, value in vars(args).items()
                    if key not in {"write_sample", "input", "assume_compatible_exclusive_counts"})
                    or args.assume_compatible_exclusive_counts):
                parser.error("--write-sample cannot be combined with alignment options")
            create_sample_data(args.write_sample)
            print(f"Wrote synthetic filmmaker example to {args.write_sample}")
        else:
            _align_file(args)
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))


def _align_file(args):
    limits = dict(start_year=START_YEAR, end_year=END_YEAR,
                  available_start_year=START_YEAR, available_end_year=END_YEAR)
    settings = {key: value if getattr(args, key) is None else getattr(args, key)
                for key, value in limits.items()}
    settings["assume_compatible_exclusive_counts"] = args.assume_compatible_exclusive_counts
    if args.roster is None:
        rows = align_trivariant_series(load_observations(args.input), **settings)
        output = args.output_csv or Path("trivariant_1800_2022_aligned.csv")
        write_aligned_csv(rows, output)
    else:
        from .variants import VARIANT_OUTPUT_FIELDS, align_roster_file

        rows = align_roster_file(args.input, args.roster, **settings)
        output = args.output_csv or Path("variant_counts_aligned.csv")
        write_csv(rows, output, VARIANT_OUTPUT_FIELDS)
    print(f"Wrote {len(rows)} source-specific annual rows to {output}")


if __name__ == "__main__":
    main()
