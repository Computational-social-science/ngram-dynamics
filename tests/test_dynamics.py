import csv
import json
import subprocess
import sys

import pytest

from temporal_rank import analyze, diagnose, rank_crossings, sorting_loss


def panel(rows):
    return [
        dict(group="Corpus / café", year=year, variant=variant, frequency=fraction)
        for year, values in rows.items() for variant, fraction in zip("ABC", values, strict=True)
    ]


def test_full_rank_displacements_and_top_k_membership_are_separate():
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".2", ".4", ".3"),
                  2002: (".2", ".4", ".3")})
    result = analyze(rows, endpoint=2002)
    full, = result["groups"]
    assert full["N0"] == 3
    assert full["years"][0]["ranks"][0] == dict(variant="A", rank=1, R_N0=1/3)
    assert full["years"][1]["ranks"][2] == dict(variant="A", rank=3, R_N0=1)
    assert [row["o_t"] for row in full["years"]] == [1, 1, 1]
    first, second = full["transitions"]
    assert first["entrants"] == first["exits"] == [] and first["F_t"] == 0
    assert [row["change"] for row in first["displacement"]] == [2, -1, -1]
    assert sum(row["change"] for row in first["displacement"]) == 0
    assert all(row["changed"] and not row["prior_exited"] and not row["current_entered"]
               for row in first["positions"])
    assert not any(row["changed"] for row in second["positions"])
    assert full["position_changes"] == [
        dict(rank=rank, changes=1, comparable_transitions=2, C_R=.5) for rank in (1, 2, 3)]

    top, = analyze(rows, endpoint=2002, top_k=2)["groups"]
    shift = top["transitions"][0]
    assert shift["entrants"] == ["C"] and shift["exits"] == ["A"] and shift["F_t"] == .5
    assert shift["displacement"] == [dict(variant="B", old_rank=2, new_rank=1, change=-1)]
    assert shift["positions"] == [
        dict(rank=1, previous="A", current="B", changed=True, prior_exited=True, current_entered=False),
        dict(rank=2, previous="B", current="C", changed=True, prior_exited=False, current_entered=True)]
    assert [row["o_t"] for row in top["years"]] == [1, 1.5, 1.5]
    assert [(row["changes"], row["comparable_transitions"]) for row in top["position_changes"]] == [(1, 2), (1, 2)]


def test_unresolved_full_list_does_not_remove_supported_pair():
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".2", ".4", None),
                  2002: (".2", ".3", ".1"), 2003: (".4", ".3", "0"),
                  2004: (".4", ".3", ".3")})
    result = analyze(rows, endpoint=2004, top_k=2)
    group, = result["groups"]
    assert [row["status"] for row in group["years"]] == ["ranked", "missing", "ranked", "zero", "tie"]
    assert all(row["ranks"] is None for row in group["years"] if row["status"] != "ranked")
    assert all(row["F_t"] is None and row["positions"] is None for row in group["transitions"])
    assert all(row["C_R"] is None for row in group["position_changes"])
    pair = result["pairs"][0]
    assert (pair["ordered_years"], pair["adjacent_ordered_pairs"], pair["switches"], pair["C1"]) == (5, 4, 2, .5)
    assert pair["both_directions"] is True
    assert pair["leader_runs"] == [
        dict(higher="A", lower="B", start_year=2000, end_year=2000, years=1),
        dict(higher="B", lower="A", start_year=2001, end_year=2002, years=2),
        dict(higher="A", lower="B", start_year=2003, end_year=2004, years=2)]


def test_gap_never_counts_as_an_adjacent_switch_and_abstentions_remain_distinct():
    rows = panel({2000: (".4", ".3", ".2"), 2002: (".2", ".3", ".1"), 2003: ("0", "0", ".1"),
                  2004: ("0", ".3", ".1"), 2005: (".4", ".4", ".1")})
    pair = analyze(rows, endpoint=2005)["pairs"][0]
    assert [year["status"] for year in pair["years"]] == [
        "ordered", "missing", "ordered", "double_zero", "one_zero", "positive_tie"]
    assert pair["both_directions"] and pair["switches"] == pair["adjacent_ordered_pairs"] == 0
    assert pair["C1"] is None


def test_diagnostics_report_annual_leader_runs_and_sampled_denominators():
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".4", ".3", ".2"),
                  2002: (".2", ".4", ".3"), 2003: (".4", "0", None),
                  2004: (".2", ".4", ".3"), 2005: (".5", ".5", ".2"),
                  2006: (".4", ".3", ".2"), 2007: (".4", ".3", ".2")})
    report = analyze(rows, endpoint=2007, stride=2, lags=(1, 2))
    result = diagnose(report)
    observed, = result["groups"]
    assert (result["operator"], result["abbreviation"]) == ("Temporal Rank Dynamics", "TRD")
    assert observed["coverage"] == dict(
        calendar_years=8, expected_cells=24, observed_cells=23, missing_cells=1, zero_cells=1,
        year_status_counts=dict(ranked=6, missing=1, zero=0, tie=1),
        years_with_missing=1, years_with_zero=1, years_with_positive_ties=1,
    )
    assert observed["leader_runs"] == [
        dict(leader="A", start_year=2000, end_year=2001, years=2),
        dict(leader="B", start_year=2002, end_year=2002, years=1),
        dict(leader="B", start_year=2004, end_year=2004, years=1),
        dict(leader="A", start_year=2006, end_year=2007, years=2),
    ]
    assert observed["leader_changes"] == dict(
        changes=1, comparable_annual_transitions=3, possible_annual_transitions=7)
    assert observed["endpoint"] == dict(year=2007, status="ranked", abstained=False,
                                        ranks=report["groups"][0]["years"][-1]["ranks"])
    split = observed["success_split"]
    assert split["effective_c"] == 1/3 and split["warning"]
    denom = observed["denominators"]
    assert (denom["stride"], denom["sampled_years"], denom["ranked_sampled_years"]) == (2, 4, 4)
    assert (denom["flux"], denom["turnover"]) == (3, 3)
    first, second = denom["success_by_lag"]
    assert first == dict(lag=1, lag_years=2, top=1, bottom=2, support=dict(
        possible_windows=3, endpoint_supported_windows=3, gap_free_windows=1, excluded_gap_windows=2))
    assert second == dict(lag=2, lag_years=4, top=0, bottom=0, support=dict(
        possible_windows=2, endpoint_supported_windows=2, gap_free_windows=0, excluded_gap_windows=2))
    assert report == analyze(rows, endpoint=2007, stride=2, lags=(1, 2))
    later = dict(group="Corpus / café", year=2008, variant="D", frequency=".9")
    assert diagnose(analyze([*rows, later], endpoint=2007, stride=2, lags=(1, 2))) == result


def test_diagnostics_do_not_promote_pair_orders_or_fill_omitted_years():
    rows = panel({2000: (".4", ".3", ".2"), 2002: (".2", ".4", ".3"),
                  2003: (".2", ".4", ".4")})
    observed, = diagnose(analyze(rows, endpoint=2003, top_k=1))["groups"]
    assert observed["endpoint"] == dict(year=2003, status="tie", abstained=True, ranks=None)
    assert observed["coverage"]["missing_cells"] == 3
    assert observed["leader_changes"] == dict(
        changes=0, comparable_annual_transitions=0, possible_annual_transitions=3)
    assert observed["success_split"]["top_size"] == 0 and observed["success_split"]["warning"]
    assert observed["denominators"]["success_by_lag"][0]["top"] is None
    exact, = diagnose(analyze(rows, endpoint=2003, top_k=2))["groups"]
    assert exact["success_split"]["warning"] is None


def test_precision_comparison_and_future_leakage():
    one, two = ".40000000000000000000001", ".40000000000000000000002"
    rows = panel({2000: (one, two, "1E-5000"), 2001: (two, one, "1E-5000")})
    report = analyze(rows, endpoint=2001)
    ab = report["pairs"][0]
    assert [row["higher"] for row in ab["years"]] == ["B", "A"]
    assert [row["first_fraction"] for row in ab["years"]] == ["0"+one, "0"+two]
    assert ab["switches"] == 1 and ab["C1"] == 1
    later = dict(group="Corpus / café", year=2002, variant="D", frequency="0.9")
    assert analyze([*reversed(rows), later], endpoint=2001) == report


@pytest.mark.parametrize("top_k", [True, 0, 4, 1.5])
def test_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k"):
        analyze(panel({2000: (".1", ".2", ".3")}), endpoint=2000, top_k=top_k)


def test_dependency_free_cli_from_unrelated_directory(tmp_path, isolated_rank_env):
    file = tmp_path/"counts.csv"
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".2", ".4", ".3")})
    with file.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    cmd = [sys.executable, "-B", "-S", "-m", "temporal_rank", str(file), "--endpoint", "2001", "--top-k", "2"]
    process = subprocess.run(cmd, cwd=tmp_path, env=isolated_rank_env, capture_output=True, text=True, check=True)
    report = json.loads(process.stdout)
    assert report == analyze(rows, endpoint=2001, top_k=2)
    assert report["source"]["doi"] == "10.1038/s41467-022-29256-x"
    assert report["method"] == "dynamics"
    assert "area" not in report["pairs"][0]
    with_diagnostics = subprocess.run([*cmd, "--diagnostics"], cwd=tmp_path, env=isolated_rank_env,
                                      capture_output=True, text=True, check=True)
    assert json.loads(with_diagnostics.stdout) == dict(report, diagnostics=diagnose(report))
    trend = subprocess.run([*cmd[:-2], "--diagnostics", "--method", "trend"], cwd=tmp_path, env=isolated_rank_env,
                           capture_output=True, text=True)
    assert trend.returncode == 2
    assert "--diagnostics requires --method dynamics" in trend.stderr
    version = subprocess.run([*cmd[:5], "--version"], cwd=tmp_path, env=isolated_rank_env,
                             capture_output=True, text=True, check=True)
    assert version.stdout.strip() == "Temporal Rank Dynamics (TRD) 0.3.1"


def test_rank_crossings_keep_exact_case_and_reveal_a_rank_preserving_exchange():
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".2", ".3", ".4"),
                  2002: (".2", ".4", ".3")})
    for row in rows:
        if row["variant"] == "C":
            row["variant"] = "a"
    group, = analyze(rows, endpoint=2002, pairs="none")["groups"]
    crossings = rank_crossings(group, variant="B")
    assert crossings == [
        dict(from_year=2000, to_year=2001, status="observed", rank_before=2, rank_after=2,
             change=0, newly_above=["a"], no_longer_above=["A"], gross_crossings=2, offsetting_pairs=1),
        dict(from_year=2001, to_year=2002, status="observed", rank_before=2, rank_after=1,
             change=-1, newly_above=[], no_longer_above=["a"], gross_crossings=1, offsetting_pairs=0),
    ]
    for row in crossings:
        assert row["change"] == len(row["newly_above"]) - len(row["no_longer_above"])
        assert row["gross_crossings"] == abs(row["change"]) + 2 * row["offsetting_pairs"]


def test_rank_crossings_leave_missing_zero_and_tied_windows_unknown():
    rows = panel({2000: (".4", ".3", ".2"), 2002: (".2", ".3", ".1"),
                  2003: (".4", ".3", "0"), 2004: (".4", ".3", ".3"),
                  2005: (".4", ".3", ".2"), 2006: (".4", ".3", ".2")})
    group, = analyze(rows, endpoint=2006, pairs="none")["groups"]
    result = rank_crossings(group, variant="A")
    assert [(row["from_year"], row["to_year"]) for row in result] == [
        (year, year + 1) for year in range(2000, 2006)]
    assert [(row["rank_before"], row["rank_after"]) for row in result] == [
        (1, None), (None, 2), (2, None), (None, None), (None, 1), (1, 1)]
    for row in result[:-1]:
        assert row["status"] == "unknown"
        assert all(row[field] is None for field in (
            "change", "newly_above", "no_longer_above", "gross_crossings", "offsetting_pairs"))
    assert result[-1] == dict(from_year=2005, to_year=2006, status="observed", rank_before=1,
                              rank_after=1, change=0, newly_above=[], no_longer_above=[],
                              gross_crossings=0, offsetting_pairs=0)


def test_rank_crossings_reject_unknown_variants_and_truncated_groups():
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".2", ".4", ".3")})
    group, = analyze(rows, endpoint=2001, pairs="none")["groups"]
    with pytest.raises(ValueError, match="Unknown variant"):
        rank_crossings(group, variant="a")
    truncated, = analyze(rows, endpoint=2001, top_k=2, pairs="none")["groups"]
    with pytest.raises(ValueError, match="top-k"):
        rank_crossings(truncated, variant="A")


@pytest.mark.parametrize(("corruption", "message"), [
    ("skipped_year", "consecutive annual calendar"),
    ("duplicate_variant", "variant in ranked positions"),
    ("outside_variant", "variant in ranked positions"),
    ("wrong_ordinal", "ordinal in ranked positions"),
    ("missing_position", "complete ranked positions"),
    ("ranks_for_missing", "unknown rank observation"),
])
def test_rank_crossings_reject_malformed_ledgers(corruption, message):
    rows = panel({2000: (".4", ".3", ".2"), 2001: (".2", ".4", ".3")})
    group, = analyze(rows, endpoint=2001, pairs="none")["groups"]
    second = group["years"][1]
    if corruption == "skipped_year":
        second["year"] += 1
    elif corruption == "duplicate_variant":
        second["ranks"][1]["variant"] = second["ranks"][0]["variant"]
    elif corruption == "outside_variant":
        second["ranks"][0]["variant"] = "other"
    elif corruption == "wrong_ordinal":
        second["ranks"][0]["rank"] = True
    elif corruption == "missing_position":
        second["ranks"].pop()
    else:
        second["status"] = "missing"
    with pytest.raises(ValueError, match=message):
        rank_crossings(group, variant="A")


def test_sorting_loss_attested_two_year_slices():
    # Published Google Books English, unsmoothed exact case, 2008 and 2009.
    pairs = (
        (("a", "in"), ("0.011728622019290924", "0.012035679072141647"),
         ("0.01223743986338377", "0.012108121998608112"),
         ("0.0002906303852796555", "0.0002906303852796555", "0")),
        (("are", "I"), ("0.0030669658444821835", "0.0030624892096966505"),
         ("0.0030627583619207144", "0.003682415932416916"),
         ("0.0003120671026408673", "0.0003078596200793982", "0.0000042074825614691")),
    )
    for (left, right), before, after, (named, ranked, loss) in pairs:
        records = [dict(group="Books", year=year, variant=label, frequency=score)
                   for year, scores in ((2008, before), (2009, after))
                   for label, score in zip((left, right), scores, strict=True)]
        group, = analyze(records, endpoint=2009, pairs="none")["groups"]
        assert sorting_loss(group) == [
            dict(from_year=2008, to_year=2009, status="observed", named=named,
                 blocked=ranked, ranked=ranked, loss=loss, between="0"),
        ]
        separated, = sorting_loss(group, blocks={left: "left", right: "right"})
        assert (separated["blocked"], separated["between"]) == (named, loss)


def test_sorting_loss_keeps_ties_and_zeros_and_breaks_at_a_gap():
    rows = panel({2000: (".2", ".2", "0"), 2001: (".2", "0", ".2"),
                  2003: (".1", ".1", ".1"), 2004: (".2", ".1", "0")})
    group, = analyze(rows, endpoint=2004, pairs="none")["groups"]
    result = sorting_loss(group, blocks={"A": "one", "B": "two", "C": "two"})
    assert [row["status"] for row in result] == ["observed", "unknown", "unknown", "observed"]
    assert result[0] == dict(from_year=2000, to_year=2001, status="observed", named="0.2",
                             blocked="0", ranked="0", loss="0.2", between="0")
    assert result[-1] == dict(from_year=2003, to_year=2004, status="observed", named="0.1",
                              blocked="0.1", ranked="0.1", loss="0", between="0")
    assert all(row[key] is None for row in result[1:3]
               for key in ("named", "blocked", "ranked", "loss", "between"))


def test_sorting_loss_stays_exact_at_low_caller_precision():
    from decimal import Inexact, localcontext

    rows = panel({2000: (".1", "1e-70", "0"), 2001: (".1", "0", "0")})
    group, = analyze(rows, endpoint=2001, pairs="none")["groups"]
    with localcontext() as context:
        context.prec = 2
        context.Emin = -5
        context.traps[Inexact] = True
        observed, = sorting_loss(group)
    expected = "0." + 70 * "0" + "5"
    assert (observed["named"], observed["blocked"], observed["ranked"]) == (expected,) * 3
    assert (observed["loss"], observed["between"]) == ("0", "0")


@pytest.mark.parametrize("blocks", [{"A": "1", "B": "2"}, {"A": "", "B": "2", "C": "1"},
                                   {"A": 1, "B": "2", "C": "1"}, ["A", "B", "C"]])
def test_sorting_loss_rejects_bad_block_metadata(blocks):
    group, = analyze(panel({2000: (".1", ".2", ".3")}), endpoint=2000, pairs="none")["groups"]
    with pytest.raises(ValueError, match="block mapping"):
        sorting_loss(group, blocks=blocks)


@pytest.mark.parametrize(("corruption", "message"), [
    ("gap", "consecutive annual calendar"), ("truncation", "top-k"),
    ("alias", "Fraction keys"), ("duplicate", "unique variants"),
    ("sum", "Total fraction exceeds one"),
    ("negative", "outside"), ("nonfinite", "outside"), ("bad_decimal", "Invalid frequency"),
])
def test_sorting_loss_rejects_bad_fraction_ledgers(corruption, message):
    rows = panel({2000: (".1", ".2", ".3"), 2001: (".2", ".3", ".4")})
    group, = analyze(rows, endpoint=2001, pairs="none",
                     top_k=2 if corruption == "truncation" else None)["groups"]
    last = group["years"][1]
    if corruption == "gap":
        last["year"] = 2002
    elif corruption == "duplicate":
        group["variants"][-1] = "A"
    elif corruption == "alias":
        last["fractions"]["a"] = last["fractions"].pop("A")
    elif corruption in ("sum", "negative", "nonfinite", "bad_decimal"):
        last["fractions"]["A"] = {"sum": ".8", "negative": "-.1",
                                  "nonfinite": "Infinity", "bad_decimal": "a"}[corruption]
    with pytest.raises(ValueError, match=message):
        sorting_loss(group)


def test_sorting_loss_separates_within_block_and_between_block_components():
    records = [dict(group="example", year=year, variant=variant, frequency=frequency)
               for year, scores in ((2000, (".4", ".3", ".2", ".1")),
                                    (2001, (".3", ".4", ".1", ".2")))
               for variant, frequency in zip("ABCD", scores, strict=True)]
    group, = analyze(records, endpoint=2001, pairs="none")["groups"]
    row, = sorting_loss(group, blocks={"A": "pair", "B": "pair", "C": "single C", "D": "single D"})
    assert (row["named"], row["blocked"], row["ranked"], row["loss"], row["between"]) == (
        "0.2", "0.1", "0", "0.2", "0.1")


def test_sorting_loss_lag_respects_the_calendar_and_endpoint_missingness():
    rows = panel({2000: (".4", ".3", ".2"), 2010: (".2", ".3", ".4")})
    group, = analyze(rows, start_year=2000, endpoint=2011, pairs="none")["groups"]
    first, second = sorting_loss(group, lag=10)
    assert first == dict(from_year=2000, to_year=2010, status="observed", named="0.2",
                         blocked="0", ranked="0", loss="0.2", between="0")
    assert second == dict(from_year=2001, to_year=2011, status="unknown", named=None,
                          blocked=None, ranked=None, loss=None, between=None)
    assert all(row["status"] == "unknown" for row in sorting_loss(group))
    assert sorting_loss(group, lag=20) == []

    group["years"].pop(5)
    with pytest.raises(ValueError, match="consecutive annual calendar"):
        sorting_loss(group, lag=20)


@pytest.mark.parametrize("lag", [0, -1, True, 10.0, "10"])
def test_sorting_loss_rejects_invalid_lag(lag):
    group, = analyze(panel({2000: (".4", ".3", ".2")}), endpoint=2000, pairs="none")["groups"]
    with pytest.raises(ValueError, match="positive integer"):
        sorting_loss(group, lag=lag)
