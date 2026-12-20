"""Integrate differences on common observed adjacent annual intervals."""

from decimal import Context, MIN_EMIN, localcontext
from math import fsum


_FREQUENCY_CONTEXT = Context(prec=34, Emin=MIN_EMIN)


def integrate(years, first, second):
    """Return descriptive trapezoid areas from aligned calendar-year fractions.

    Each valid one-year interval uses both series at both endpoints. None
    denotes missing data. A recorded zero is an interpolation endpoint.
    """
    years, first, second = tuple(years), tuple(first), tuple(second)
    if (not len(years) == len(first) == len(second) or not years
            or any(type(year) is not int for year in years)
            or any(b - a != 1 for a, b in zip(years, years[1:]))):
        raise ValueError("Expected a nonempty consecutive annual calendar and aligned fractions")
    if any(v is not None and (type(v) not in (int, float) or not 0 <= v <= 1)
           for series in (first, second) for v in series):
        raise ValueError("Expected observed fractions in [0, 1] or None for missing")

    return _integrate(years, first, second, fsum)


def _integrate_decimal(years, first, second):
    """Retain decimal differences for directions, crossings and areas."""
    # The panel supplies a validated, aligned calendar and Decimal levels.
    # A bounded precision context avoids aligning arbitrary exponent scales
    # exactly while preserving useful precision in small differences.
    with localcontext(_FREQUENCY_CONTEXT):
        return _integrate(years, first, second, sum)


def _integrate(years, first, second, add):
    leaders = []
    coverage, first_areas, second_areas, positive, negative = [], [], [], [], []
    all_zero = True
    any_difference = False
    twice_magnitudes = []

    def add_leader(start, end, d0, d1, duration):
        sign = d0 or d1
        leader = "first" if sign > 0 else "second" if sign < 0 else "tie"
        twice_area = (abs(d0) + abs(d1)) * duration
        if leader == "first":
            positive.append(twice_area)
        elif leader == "second":
            negative.append(twice_area)
        duration_years = duration if type(duration) is int else float(duration)
        if leaders and leaders[-1]["leader"] == leader and leaders[-1]["end_year"] == start:
            leaders[-1]["end_year"] = end
            leaders[-1]["duration_years"] += duration_years
            twice_magnitudes[-1].append(twice_area)
        else:
            leaders.append(dict(leader=leader, start_year=start, end_year=end,
                                duration_years=duration_years))
            twice_magnitudes.append([twice_area])

    for i, (start, end) in enumerate(zip(years, years[1:])):
        a0, a1, b0, b1 = first[i], first[i+1], second[i], second[i+1]
        if None in (a0, a1, b0, b1):
            continue
        all_zero &= a0 == a1 == b0 == b1 == 0
        if coverage and coverage[-1]["end_year"] == start:
            coverage[-1]["end_year"] = end
        else:
            coverage.append(dict(start_year=start, end_year=end))
        first_areas.append(a0+a1)
        second_areas.append(b0+b1)
        d0, d1 = a0-b0, a1-b1
        any_difference |= d0 != 0 or d1 != 0
        if (d0 > 0 > d1) or (d0 < 0 < d1):
            left_fraction = abs(d0)/(abs(d0)+abs(d1))
            right_fraction = abs(d1)/(abs(d0)+abs(d1))
            crossing = start + float(left_fraction)
            add_leader(start, crossing, d0, 0, left_fraction)
            add_leader(crossing, end, 0, d1, right_fraction)
        else:
            add_leader(start, end, d0, d1, 1)

    duration = len(first_areas)
    observed = sum(a is not None and b is not None for a, b in zip(first, second, strict=True))
    if duration:
        # Sum twice the areas before halving so adjacent subnormal halves can accumulate.
        pos, neg = add(positive), add(negative)
        signal = "all_zero" if all_zero else "different" if any_difference else "equal"
        areas = dict(first_auc=float(add(first_areas)/2), second_auc=float(add(second_areas)/2),
                     net=float((pos-neg)/2), gross=float((pos+neg)/2),
                     positive_magnitude=float(pos/2), negative_magnitude=float(neg/2))
        for leader, magnitudes in zip(leaders, twice_magnitudes, strict=True):
            leader["magnitude"] = float(add(magnitudes)/2)
    else:
        signal = None
        areas = dict.fromkeys(("first_auc", "second_auc", "net", "gross",
                               "positive_magnitude", "negative_magnitude"))
    status = ("single_year" if len(years) == 1 else "no_common_interval" if not duration
              else "gaps" if duration < len(years)-1 else "complete")
    return dict(status=status, signal_status=signal, common_observed_years=observed,
                calendar_duration_years=len(years)-1, common_duration_years=duration,
                coverage=coverage, leader_intervals=leaders, interpretation="Linear interpolation within observed intervals",
                unit="annual frequency fraction × years", **areas)
