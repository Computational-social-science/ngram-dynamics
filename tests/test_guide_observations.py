"""Replay the eight guide pair ledgers against an independent Decimal oracle."""

import csv
import hashlib
import json
from decimal import Decimal
from itertools import groupby, pairwise
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from ngram_dynamics import analyze, analyze_csv, common_support, diagnose
from temporal_rank import turning_years


DATA = Path(__file__).resolve().parents[1] / "docs" / "i18n" / "data"
EXPECTED_SWITCHES = {
    "en": 0,
    "zh-CN": 3,
    "fr": 1,
    "de": 0,
    "es": 1,
    "it": 1,
    "ru": 1,
    "he": 0,
}


@pytest.fixture(scope="module")
def cases():
    sources = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
    entries = sources["cases"]
    assert len(entries) == len(EXPECTED_SWITCHES)
    assert {entry["language"] for entry in entries} == set(EXPECTED_SWITCHES)
    return {entry["language"]: entry for entry in entries}


def _read_pair(entry):
    path = DATA / entry["csv"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["csv_sha256"]
    assert len(entry["terms"]) == len(set(entry["terms"])) == 2

    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        assert reader.fieldnames == ["group", "year", "variant", "frequency"]
        rows = list(reader)

    annual = {year: {} for year in range(entry["year_start"], entry["year_end"] + 1)}
    for row in rows:
        assert row["group"] == entry["corpus"]
        cells = annual[int(row["year"])]
        term = row["variant"]
        assert term not in cells
        value = Decimal(row["frequency"])
        assert value.is_finite() and 0 < value <= 1
        cells[term] = value

    for cells in annual.values():
        assert cells.keys() == set(entry["terms"])
        assert len(set(cells.values())) == 2
    return rows, annual


def _assert_replay(report, entry, annual):
    corpus = entry["corpus"]
    # The report sorts raw labels independently of query order in the manifest.
    terms = sorted(entry["terms"])
    years = list(annual)
    orders = {
        year: sorted(cells, key=cells.__getitem__, reverse=True) if cells else None
        for year, cells in annual.items()
    }
    edges = list(pairwise(years))
    comparable = [(old, new) for old, new in edges if orders[old] and orders[new]]
    switches = [new for old, new in comparable if orders[old][0] != orders[new][0]]

    runs = []
    for order, same_order in groupby(years, key=orders.__getitem__):
        if order is not None:
            span = list(same_order)
            runs.append(dict(leader=order[0], start_year=span[0], end_year=span[-1], years=len(span)))

    group, = report["groups"]
    assert group["group"] == corpus
    assert group["variants"] == terms
    assert [row["year"] for row in group["years"]] == years
    for row in group["years"]:
        year = row["year"]
        order = orders[year]
        assert row["fractions"] == {
            term: str(annual[year][term]) if order is not None else None for term in terms
        }
        assert row["status"] == ("ranked" if order is not None else "missing")
        assert row["missing_variants"] == ([] if order is not None else terms)
        assert row["ranks"] == (
            [dict(variant=term, rank=rank, R_N0=rank / len(terms))
             for rank, term in enumerate(order, 1)] if order is not None else None
        )
    transitions = group["transitions"]
    assert [(row["from_year"], row["to_year"]) for row in transitions] == edges
    observed = [row for row in transitions if row["status"] == "observed"]
    assert [(row["from_year"], row["to_year"]) for row in observed] == comparable
    assert [row["to_year"] for row in observed if row["positions"][0]["changed"]] == switches

    diagnostics = diagnose(report)
    assert (diagnostics["start_year"], diagnostics["endpoint"]) == (years[0], years[-1])
    summary, = diagnostics["groups"]
    assert summary["group"] == corpus
    assert summary["leader_changes"] == dict(
        changes=len(switches),
        comparable_annual_transitions=len(comparable),
        possible_annual_transitions=len(edges),
    )
    assert summary["leader_runs"] == runs
    return switches


@pytest.mark.parametrize("language", EXPECTED_SWITCHES)
def test_guide_pair_matches_exact_oracle_with_and_without_roster(cases, language):
    entry = cases[language]
    rows, annual = _read_pair(entry)
    for options in ({}, {"roster": {entry["corpus"]: entry["terms"]}}):
        report = analyze(rows, start_year=entry["year_start"], endpoint=entry["year_end"], **options)
        switches = _assert_replay(report, entry, annual)
        assert len(switches) == EXPECTED_SWITCHES[language]
        if language == "zh-CN":
            assert switches == [2013, 2017, 2020]


def test_guide_pair_does_not_bridge_a_missing_switch_year(cases):
    entry = cases["zh-CN"]
    rows, annual = _read_pair(entry)
    rows = [row for row in rows if row["year"] != "2013"]
    annual[2013] = {}
    report = analyze(rows, start_year=entry["year_start"], endpoint=entry["year_end"])
    assert _assert_replay(report, entry, annual) == [2017, 2020]


def test_common_window_for_all_guides(cases):
    reports = [
        analyze_csv(DATA / entry["csv"], sources=DATA / "sources.json", endpoint=entry["year_end"])
        for entry in cases.values()
    ]
    assert all(r["groups"][0]["comparability"]["status"] == "unknown" for r in reports)
    result = common_support(*reports)
    assert result["calendar"] == [1970, 2022]
    assert result["edges"] == [[year, year + 1] for year in range(1970, 2022)]
    groups = {group["group"]: group for group in result["groups"]}
    assert len(groups) == 8
    for entry in cases.values():
        group = groups[entry["corpus"]]
        assert group["comparable_annual_transitions"] == 52
        assert len(group["available_edges"]) == entry["year_end"] - entry["year_start"]


def test_chinese_guide_late_takeover_has_insufficient_follow_up(cases):
    entry = cases["zh-CN"]
    rows, _ = _read_pair(entry)
    report = turning_years(rows, start_year=1970, endpoint=2022, roster={"zh": entry["terms"]})
    direction = report["groups"][0]["directions"]["电脑"]
    assert direction["takeover_years"] == [2013, 2020]
    assert direction["first_five_year_takeover"] == {"year": None, "status": "right_censored"}
    assert direction["unconfirmed_five_year_takeovers"] == {2020: "right_censored"}


def test_historical_request_record_matches_guide_terms_and_edition_labels(cases):
    from usage_frequency.profiles import EDITIONS

    entries = json.loads((DATA.parents[1] / "edition-checks.json").read_text(encoding="utf-8"))["sources"]
    guides = {case["corpus"]: case for lang, case in cases.items() if lang != "en"}
    assert len(entries) == 14
    assert {e["corpus"] for e in entries} == {f"{code}-{v}" for code in guides for v in (2012, 2019)}
    for entry in entries:
        base, tag, end = EDITIONS[entry["corpus"]]
        case = guides[base]
        assert (entry["tag"], entry["last"], entry["start"]) == (tag, end, case["year_start"])
        assert entry["rows"] == 2 * (end - case["year_start"] + 1)
        assert entry["control"] == case["control"] + ":" + tag
        labels = [term + ":" + tag for term in case["terms"]] + [entry["control"]]
        url = urlsplit(entry["request_url"])
        assert (url.scheme, url.netloc, url.path) == ("https", "books.google.com", "/ngrams/json")
        assert parse_qs(url.query, strict_parsing=True) == dict(
            content=[",".join(labels)], year_start=[str(case["year_start"])], year_end=[str(end)],
            corpus=[base], smoothing=["0"])
    assert sum(entry["rows"] for entry in entries) == 2086
