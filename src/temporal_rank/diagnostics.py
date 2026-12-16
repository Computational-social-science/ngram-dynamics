"""Coverage and interpretation diagnostics for an existing TRD report."""

from collections import Counter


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
