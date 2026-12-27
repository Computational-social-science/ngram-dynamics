"""Coverage and interpretation diagnostics for an existing TRD report."""

from collections import Counter
from itertools import pairwise


def _group_diagnostics(group):
    years = group["years"]
    statuses = Counter(row["status"] for row in years)
    missing = sum(len(row["missing_variants"]) for row in years)
    zeros = sum(len(row["zero_variants"]) for row in years)
    expected = len(years) * len(group["variants"])

    leader_runs = []
    for row in years:
        if row["ranks"] is None:
            continue
        year, leader = row["year"], row["ranks"][0]["variant"]
        if (leader_runs and leader_runs[-1]["leader"] == leader
                and leader_runs[-1]["end_year"] == year - 1):
            leader_runs[-1]["end_year"] = year
            leader_runs[-1]["years"] += 1
        else:
            leader_runs.append(dict(leader=leader, start_year=year, end_year=year, years=1))

    final = years[-1]
    leader_changes = group["position_changes"][0]
    measures = group["measures"]
    # The requested c is serialized as a float in the existing report.
    split = measures["success_surprise"][0]
    warning = None
    if split["status"] == "no_two_regions":
        warning = "The requested success fraction leaves no top region at this list size."
    elif split["effective_c"] != split["c"]:
        warning = "The requested success fraction rounds down to a whole number of ranks."

    return dict(
        group=group["group"],
        coverage=dict(
            calendar_years=len(years), expected_cells=expected, observed_cells=expected-missing,
            missing_cells=missing, zero_cells=zeros,
            year_status_counts={status: statuses[status] for status in ("ranked", "missing", "zero", "tie")},
            years_with_missing=sum(bool(row["missing_variants"]) for row in years),
            years_with_zero=sum(bool(row["zero_variants"]) for row in years),
            years_with_positive_ties=sum(row["positive_ties"] for row in years),
        ),
        leader_changes=dict(changes=leader_changes["changes"],
                            comparable_annual_transitions=leader_changes["comparable_transitions"],
                            possible_annual_transitions=len(group["transitions"])),
        leader_runs=leader_runs,
        endpoint=dict(year=final["year"], status=final["status"], abstained=final["ranks"] is None,
                      ranks=None if final["ranks"] is None else [dict(rank) for rank in final["ranks"]]),
        success_split=dict(N0=group["N0"], c=split["c"], top_size=split["top_size"],
                           effective_c=split["effective_c"], increment=1/group["N0"], warning=warning),
        denominators=dict(
            stride=measures["sampling"]["stride"], sampled_years=measures["sampling"]["T_eff"],
            ranked_sampled_years=measures["sampling"]["ranked_years"],
            sampled_adjacent_support=dict(measures["sampling"]["adjacent_support"]),
            flux=measures["flux"]["denominator"], turnover=measures["turnover"]["denominator"],
            success_by_lag=[
                dict(lag=matrix["lag"], lag_years=matrix["lag_years"], support=dict(matrix["support"]),
                     top=None if matrix["rows"] is None else matrix["rows"]["top"]["denominator"],
                     bottom=None if matrix["rows"] is None else matrix["rows"]["bottom"]["denominator"])
                for matrix in measures["success_surprise"]
            ],
        ),
    )


def diagnose(report):
    """Summarize an ``analyze`` report without reranking or changing its data.

    Coverage and leader summaries use the original annual calendar, regardless
    of stride. Missing, zero and positive-tie indicators may overlap. Denominator
    counts for the published measures retain their sampling and lag units.
    """
    from . import OPERATOR_ABBREVIATION, OPERATOR_NAME

    if report.get("method") != "dynamics":
        raise ValueError("Diagnostics require a Temporal Rank Dynamics analysis report")
    return dict(operator=OPERATOR_NAME, abbreviation=OPERATOR_ABBREVIATION,
                start_year=report["start_year"], endpoint=report["endpoint"],
                groups=[_group_diagnostics(group) for group in report["groups"]])


def _leader_edges(group, scope):
    if scope == "full_order":
        return {(edge["from_year"], edge["to_year"]): edge["positions"][0]["changed"]
                for edge in group["transitions"] if edge["status"] == "observed"
                and edge["to_year"] == edge["from_year"] + 1}
    if "rank_evidence" not in group:
        raise ValueError("Leader support requires an analysis with rank_evidence")
    years = group["rank_evidence"]["positive_only"]["years"]
    return {(first["year"], second["year"]): first["leader"] != second["leader"]
            for first, second in pairwise(years) if second["year"] == first["year"] + 1
            and first["leader"] is not None and second["leader"] is not None}


def _report_normalization(report):
    policy = report.get("normalization")
    profile = report.get("viewer_source", {}).get("profile", {})
    source_policy = profile.get("normalization")
    if policy is not None and source_policy is not None and policy != source_policy:
        raise ValueError("Conflicting normalization metadata in analysis report")
    return policy if policy is not None else source_policy


def common_support(report, *other_reports, scope="full_order"):
    """Count leader changes on common resolvable annual edges across reports.

    Full-order support requires a strict positive ranking of the complete roster.
    Leader support uses positive-only rank evidence and allows ties below the
    unique leader. Each group's available edges retain its own original window.
    The common calendar is the inclusive intersection of the report windows.
    An empty edge intersection has no change count.
    """
    reports = (report, *other_reports)
    if any(item.get("method") != "dynamics" or not item.get("groups") for item in reports):
        raise ValueError("Common support requires Temporal Rank Dynamics analysis reports")
    if scope not in ("full_order", "leader"):
        raise ValueError("scope must be 'full_order' or 'leader'")
    if other_reports:
        policies = {_report_normalization(item) for item in reports}
        if "none" in policies and policies != {"none"}:
            raise ValueError("Cannot combine raw identities with different or unknown normalization policies")

    by_group = {}
    for item in reports:
        for group in item["groups"]:
            name = group["group"]
            if name in by_group:
                raise ValueError(f"Duplicate group across common-support inputs: {name!r}")
            by_group[name] = _leader_edges(group, scope)
    start = max(item["start_year"] for item in reports)
    end = min(item["endpoint"] for item in reports)
    calendar = [start, end] if start <= end else None
    shared = sorted(set.intersection(*(set(edges) for edges in by_group.values()))) if calendar else []
    return dict(
        scope=scope, calendar=calendar, edges=[list(edge) for edge in shared],
        groups=[dict(group=group, changes=sum(edges[edge] for edge in shared) if shared else None,
                     comparable_annual_transitions=len(shared),
                     available_edges=[list(edge) for edge in sorted(edges)])
                for group, edges in by_group.items()],
    )
