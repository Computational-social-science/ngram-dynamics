"""Archive-independent dating and score comparisons for pair takeovers."""

from collections.abc import Mapping
from enum import Enum
from itertools import combinations


PERSISTENCE = 5


class Unresolved(Enum):
    MISSING = "missing"
    TIE = "tie"
    ZERO = "zero"


def classify_pair(first, second, terms):
    """Resolve a pair from validated nonnegative frequencies or missing values."""
    if first is None or second is None:
        return Unresolved.MISSING
    if first == 0 or second == 0:
        return Unresolved.ZERO
    if first == second:
        return Unresolved.TIE
    return terms[0] if first > second else terms[1]


def dated(year, *, status="resolved", **fields):
    return dict(year=year, status=status, **fields)


def _terms(terms, leader):
    try:
        first_term, second_term = terms
    except (TypeError, ValueError) as exc:
        raise ValueError("Require exactly two distinct terms") from exc
    if (isinstance(terms, str) or not isinstance(first_term, str) or not first_term
            or not isinstance(second_term, str) or not second_term or first_term == second_term):
        raise ValueError("Require exactly two distinct terms")
    if leader not in (first_term, second_term):
        raise ValueError("Leader must be one of the two terms")
    return first_term, second_term


def _annual_states(states, start_year, end_year, terms):
    if type(start_year) is not int or type(end_year) is not int or start_year > end_year:
        raise ValueError("Require an inclusive integer calendar")
    if not isinstance(states, Mapping):
        raise ValueError("Require annual states as a year-to-state mapping")
    for year, state in states.items():
        if type(year) is not int or not start_year <= year <= end_year:
            raise ValueError(f"Year outside the requested calendar: {year!r}")
        if state not in terms and not isinstance(state, Unresolved):
            raise ValueError(f"Unknown annual state at {year}: {state!r}")
    return [states.get(year, Unresolved.MISSING) for year in range(start_year, end_year + 1)]


def _terminal(states, start, leader, rival):
    if isinstance(states[-1], Unresolved):
        return dated(None, status="unresolved", boundary=states[-1].value)
    if states[-1] == rival:
        return dated(None, status="absent")
    onset = len(states) - 1
    while onset and states[onset - 1] == leader:
        onset -= 1
    if not onset:
        return dated(start, status="left_censored", boundary="window_start")
    if isinstance(states[onset - 1], Unresolved):
        return dated(start + onset, status="unresolved", boundary=states[onset - 1].value)
    return dated(start + onset)


def summarize_takeovers(states, *, start_year, end_year, terms, leader):
    """Date directional takeovers on an explicit inclusive annual calendar.

    Map integer years to a literal leader or to an Unresolved status. Omitted
    years are missing. Pass the desired calendar explicitly to retain boundary
    censoring. Five-year persistence includes the takeover year.
    """
    first_term, second_term = _terms(terms, leader)

    start = start_year
    states = _annual_states(states, start_year, end_year, (first_term, second_term))
    rival = second_term if leader == first_term else first_term
    takeovers = [i for i in range(1, len(states)) if states[i-1:i+1] == [rival, leader]]
    unresolved = [i for i, state in enumerate(states) if isinstance(state, Unresolved)]
    first = takeovers[0] if takeovers else len(states)
    first_status = "resolved" if takeovers else "absent"
    if states[0] == leader:
        first_status = "left_censored"
    elif any(i < first for i in unresolved):
        first_status = "unresolved"

    persistent = []
    pending = {}
    for i in takeovers:
        window = states[i:i+PERSISTENCE]
        if rival in window:
            continue
        if len(window) == PERSISTENCE and all(state == leader for state in window):
            persistent.append(i)
        else:
            contains_gap = any(isinstance(state, Unresolved) for state in window)
            pending[i] = "unresolved" if contains_gap else "right_censored"
    first_persistent = persistent[0] if persistent else len(states)
    persistent_status = "resolved" if persistent else "absent"
    if states[0] == leader:
        persistent_status = "left_censored"
    elif any(i < first_persistent for i in unresolved):
        persistent_status = "unresolved"
    else:
        persistent_status = next((status for i, status in pending.items() if i < first_persistent),
                                 persistent_status)

    return dict(
        takeover_years=[start + i for i in takeovers],
        unresolved_years={status.value: [start + i for i in unresolved if states[i] == status]
                          for status in Unresolved},
        first_observed_takeover=dated(start + first if takeovers else None, status=first_status),
        first_five_year_takeover=dated(start + first_persistent if persistent else None,
                                       status=persistent_status),
        unconfirmed_five_year_takeovers={start + i: status for i, status in pending.items()},
        terminal_lead_onset=_terminal(states, start, leader, rival),
    )


def _edition_contrast(before, after, calendars, resolved, start_year):
    different, unknown = [], []
    for year, (a, b) in enumerate(zip(calendars[before], calendars[after], strict=True), start_year):
        if isinstance(a, Unresolved) or isinstance(b, Unresolved):
            unknown.append(year)
        elif a != b:
            different.append(year)
    classification, shift, witness = "indeterminate", None, None
    if before in resolved and after in resolved:
        shift = resolved[after] - resolved[before]
        classification = "shifted" if shift else "same_onset"
        if shift:
            witness = max(resolved[before], resolved[after]) - 1
    return dict(before=before, after=after, classification=classification,
                disagreement_years=different, unresolved_years=unknown,
                onset_shift=shift, witness_year=witness)


def terminal_support(versions, *, start_year, end_year, terms, leader):
    """Compare terminal-leading onsets supported by the supplied versions.

    Each version maps calendar years to leaders or Unresolved statuses. A
    bound describes compatibility with those annual states. The lower bound
    follows the last known rival lead, or is open if none is observed. The
    upper bound starts the confirmed focal suffix. Both bounds are absent
    when no strict focal lead is observed at the endpoint. The envelope spans
    edition-specific bounds. It does not assign probability to any year.
    Edition pairs follow the insertion order of the supplied mapping.
    """
    terms = _terms(terms, leader)
    rival = terms[1] if leader == terms[0] else terms[0]
    if not isinstance(versions, Mapping) or not versions:
        raise ValueError("Require a nonempty mapping of editions to annual states")
    calendars = {}
    editions = {}
    for edition, states in versions.items():
        if not isinstance(edition, str) or not edition.strip():
            raise ValueError("Edition labels must be nonblank strings")
        annual = _annual_states(states, start_year, end_year, terms)
        calendars[edition] = annual
        terminal = _terminal(annual, start_year, leader, rival)
        upper = terminal["year"]
        lower = None
        if upper is not None:
            lower = next((end_year - offset + 1 for offset, state in enumerate(reversed(annual))
                          if state == rival), None)
        editions[edition] = dict(terminal=terminal, lower=lower, upper=upper)

    resolved = {edition: result["terminal"]["year"] for edition, result in editions.items()
                if result["terminal"]["status"] == "resolved"}
    years = sorted(set(resolved.values()))
    all_resolved = len(resolved) == len(editions)
    envelope = suffix = None
    if all(result["upper"] is not None for result in editions.values()):
        upper = max(result["upper"] for result in editions.values())
        lows = [result["lower"] for result in editions.values()]
        envelope = dict(lower=None if None in lows else min(lows), upper=upper)
        suffix = [upper, end_year]

    contrasts = [_edition_contrast(before, after, calendars, resolved, start_year)
                 for before, after in combinations(editions, 2)]
    return dict(years=[start_year, end_year], terms=list(terms), leader=leader,
                editions=editions, across_editions=dict(
                    resolved_years=years, all_resolved=all_resolved,
                    resolved_hull=[years[0], years[-1]] if all_resolved else None,
                    common_confirmed_suffix=suffix, onset_envelope=envelope,
                ), contrasts=contrasts)
