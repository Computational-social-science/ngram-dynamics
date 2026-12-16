"""Validate the long-format annual observations independently of an estimator."""

from collections import defaultdict
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import re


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


def panel(records, start_year, endpoint):
    endpoint = integer_year(endpoint)
    rows = {}
    for row_number, row in enumerate(records, 1):
        if not isinstance(row, Mapping) or set(row) != set(FIELDS):
            raise ValueError(f"Record {row_number} needs group, year, variant and frequency")
        name, variant = (row[key] for key in ("group", "variant"))
        if any(not isinstance(x, str) or not x.strip() for x in (name, variant)):
            raise ValueError(f"Record {row_number} needs nonblank group and variant names")
        key = name, variant, integer_year(row["year"])
        if key in rows:
            raise ValueError(f"Duplicate group/variant/year: {key!r}")
        rows[key] = fraction(row["frequency"])
    if not rows:
        raise ValueError("No annual records supplied")
    past = [year for _, _, year in rows if year <= endpoint]
    if not past:
        raise ValueError("No records through the requested endpoint")
    first_year = min(past) if start_year is None else integer_year(start_year)
    if first_year > endpoint:
        raise ValueError("start_year must be at or before endpoint")
    years = range(first_year, endpoint+1)
    groups = defaultdict(lambda: defaultdict(dict))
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
