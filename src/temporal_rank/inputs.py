"""Validate the long-format annual observations independently of an estimator."""

from collections import defaultdict
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import re
from unicodedata import normalize


FIELDS = ("group", "year", "variant", "frequency")


def integer_year(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]+", value.strip()):
        return int(value)
    raise ValueError(f"Expected an integer year: {value!r}")


def fraction(value):
    if value is None or isinstance(value, str) and not value.strip():
        return None
    if type(value) not in (int, float, str, Decimal):
        raise ValueError(f"Expected a frequency fraction or blank: {value!r}")
    try:
        exact = Decimal(str(value).strip())
    except InvalidOperation as error:
        raise ValueError(f"Invalid frequency fraction: {value!r}") from error
    if not exact.is_finite() or not 0 <= exact <= 1:
        raise ValueError(f"Frequency fraction outside [0, 1]: {value!r}")
    return exact


def _check_canonical_collisions(identities):
    seen = {}
    for group, variant in dict.fromkeys(identities):
        key = group, normalize("NFC", variant)
        prior = seen.setdefault(key, variant)
        if prior != variant:
            raise ValueError(f"NFC collision in group {group!r}: {prior!r} and {variant!r}; "
                             "use normalization='none' only for intentionally distinct raw identities")


def parse_roster(roster, normalization="NFC"):
    """Validate a declared roster and return raw candidate lists and optional relations."""
    if normalization not in ("NFC", "none"):
        raise ValueError("normalization must be 'NFC' or 'none'")
    if roster is None:
        return {}, {}
    if not isinstance(roster, Mapping) or not roster:
        raise ValueError("The roster must be a nonempty mapping of groups to candidate declarations")
    declared, relations = {}, {}
    for group, specification in roster.items():
        variants = specification
        if isinstance(specification, Mapping):
            if set(specification) != {"variants", "relation"}:
                raise ValueError(f"Roster group {group!r} must declare variants and relation")
            relation = specification["relation"]
            if not isinstance(relation, str) or not relation.strip() or not relation.isprintable():
                raise ValueError(f"Invalid roster relation in group {group!r}")
            relations[group] = relation
            variants = specification["variants"]
        if (not isinstance(group, str) or not group.strip()
                or not isinstance(variants, (list, tuple)) or len(variants) < 2
                or any(not isinstance(variant, str) or not variant.strip() for variant in variants)
                or len(set(variants)) != len(variants)):
            raise ValueError(f"Invalid roster group or candidate list: {group!r}")
        declared[group] = list(variants)
    if normalization == "NFC":
        _check_canonical_collisions((group, variant) for group, variants in declared.items() for variant in variants)
    return declared, relations


def _panel_rows(records, declared):
    allowed = {name: set(variants) for name, variants in declared.items()}
    rows = {}
    for row_number, row in enumerate(records, 1):
        if not isinstance(row, Mapping) or set(row) != set(FIELDS):
            raise ValueError(f"Record {row_number} needs group, year, variant and frequency")
        name, variant = (row[key] for key in ("group", "variant"))
        if any(not isinstance(x, str) or not x.strip() for x in (name, variant)):
            raise ValueError(f"Record {row_number} needs nonblank group and variant names")
        if allowed and variant not in allowed.get(name, ()):
            raise ValueError(f"Undeclared roster group/variant at record {row_number}: {(name, variant)!r}")
        key = name, variant, integer_year(row["year"])
        if key in rows:
            raise ValueError(f"Duplicate group/variant/year: {key!r}")
        rows[key] = fraction(row["frequency"])
    return rows


def _first_year(rows, start_year, endpoint, declared):
    if declared and start_year is not None:
        return integer_year(start_year)
    if not rows:
        raise ValueError("No annual records supplied")
    past = [year for _, _, year in rows if year <= endpoint]
    if not past:
        raise ValueError("No records through the requested endpoint")
    return min(past) if start_year is None else integer_year(start_year)


def panel(records, start_year, endpoint, *, roster=None, normalization="NFC"):
    """Build exact raw-key annual series with optional predeclared candidates."""
    declared, _ = parse_roster(roster, normalization)
    return _panel(records, start_year, endpoint, declared, normalization)


def _panel(records, start_year, endpoint, declared, normalization):
    endpoint = integer_year(endpoint)
    rows = _panel_rows(records, declared)
    if normalization == "NFC" and not declared:
        _check_canonical_collisions((group, variant) for group, variant, _ in rows)
    first_year = _first_year(rows, start_year, endpoint, declared)
    if first_year > endpoint:
        raise ValueError("start_year must be at or before endpoint")
    years = range(first_year, endpoint+1)
    groups = defaultdict(lambda: defaultdict(dict))
    for group, variants in declared.items():
        groups[group].update((variant, {}) for variant in variants)
    for (group, variant, year), value in rows.items():
        if year in years:
            groups[group][variant][year] = value
    if not groups:
        raise ValueError("No records in the requested annual window")
    return years, {group: {variant: [by_year.get(year) for year in years]
                           for variant, by_year in sorted(forms.items())}
                   for group, forms in sorted(groups.items())}


def pair_state(first, second):
    if first is None or second is None:
        return "missing"
    if first == second == 0:
        return "double_zero"
    if first == 0 or second == 0:
        return "one_zero"
    return "positive_tie" if first == second else "positive_unequal"
