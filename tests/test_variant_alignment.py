import csv
import json

import pytest

import usage_frequency
from usage_frequency.align import main


ROSTER = {
    "zh:device": {"variants": ["电脑", "计算机"], "relation": "usage comparison"},
    "he:terms": ["סֵפֶר", "ספר", "כְּתָב", "כתב"],
}


def row(group="zh:device", variant="电脑", year=2000, count=1, **fields):
    return dict(canonical_key=group, variant_form=variant, source="fixture",
                corpus="books", release="a", year=year, match_count=count, **fields)


def aligned(rows, **kwargs):
    return usage_frequency.align_variant_series(rows, roster=ROSTER, start_year=1999,
                                                end_year=2001, **kwargs)


def test_long_form_two_and_four_candidates_preserve_statuses():
    records = [
        row(), row(variant="计算机", count=0, volume_count=0),
        row("he:terms", "ספר", count=None, observation_status="unavailable"),
        {**row(count=42), "release": "b"},
        row(variant="计算机", year=2001, count=None, observation_status="missing"),
    ]
    by_key = {(r["group"], r["release"], r["year"], r["variant"]): r
              for r in aligned(records, available_start_year=2000)}
    assert len(by_key) == (2 + 2 + 4) * 3
    a = by_key["zh:device", "a", 2000, "电脑"]
    assert a["relation"] == "usage comparison"
    assert (a["match_count"], a["observation_status"], a["year_status"]) == (1, "observed", "complete")
    assert a["group_total_count"] is a["share_numerator"] is a["share_denominator"] is None
    assert a["share_status"] == "uncertified_counts" and not a["common_corpus_denominator_verified"]
    assert by_key["zh:device", "a", 2000, "计算机"]["observation_status"] == "explicit_zero"
    assert by_key["zh:device", "a", 1999, "计算机"]["observation_status"] == "unavailable"
    assert by_key["zh:device", "a", 2001, "计算机"]["observation_status"] == "missing"
    assert by_key["zh:device", "b", 2000, "电脑"]["match_count"] == 42
    assert by_key["zh:device", "b", 2000, "计算机"]["observation_status"] == "missing"
    assert by_key["he:terms", "a", 2000, "ספר"]["observation_status"] == "unavailable"
    assert by_key["he:terms", "a", 2000, "סֵפֶר"]["observation_status"] == "missing"


def test_certification_provides_exact_integers_only_on_complete_strata():
    big = 2**56
    records = [
        row(count=big), row(variant="计算机", count=big + 1),
        row(year=1999, count=0), row(variant="计算机", year=1999, count=0),
        row(year=2001),
    ]
    values = {(r["year"], r["variant"]): r for r in aligned(records, assume_compatible_exclusive_counts=True)}
    first, second = [values[2000, v] for v in ROSTER["zh:device"]["variants"]]
    assert first["share_numerator"] == big < second["share_numerator"] == big + 1
    assert all(r["group_total_count"] == r["share_denominator"] == 2*big+1 for r in (first, second))
    assert all(type(r["share_denominator"]) is int and not r["common_corpus_denominator_verified"] for r in (first, second))
    assert values[1999, "电脑"]["group_total_count"] == 0
    assert values[1999, "电脑"]["share_status"] == "zero_total"
    assert values[1999, "电脑"]["share_denominator"] is None
    assert values[2001, "电脑"]["group_total_count"] is None
    assert values[2001, "电脑"]["year_status"] == "partial"


@pytest.mark.parametrize("rows,pattern", [
    ([row(), row()], "Duplicate"),
    ([row(variant="未声明")], "Undeclared"),
    ([row(group="other")], "Undeclared"),
    ([row(year=1999)], "outside declared"),
    ([row(count=0, observation_status="unavailable")], "Inconsistent"),
    ([row(count=1, volume_count=2)], "exceeds"),
])
def test_invalid_roster_input_is_rejected(rows, pattern):
    with pytest.raises(ValueError, match=pattern):
        aligned(rows, available_start_year=2000)


def test_roster_cli_and_incompatible_sample_flags(tmp_path):
    roster, records, output = [tmp_path / name for name in ("roster.json", "records.jsonl", "series.csv")]
    roster.write_text(json.dumps(ROSTER), encoding="utf8")
    records.write_text(json.dumps(row()) + "\n", encoding="utf8")
    main(["--input", str(records), "--roster", str(roster), "--output-csv", str(output),
          "--start-year", "2000", "--end-year", "2000"])
    with output.open(newline="", encoding="utf8") as stream:
        received = list(csv.DictReader(stream))
    assert len(received) == 2
    assert [r["match_count"] for r in received] == ["1", ""]
    with pytest.raises(SystemExit):
        main(["--write-sample", str(tmp_path/"bad.csv"), "--roster", str(roster)])
    assert not (tmp_path/"bad.csv").exists()


def test_source_corpus_and_release_define_distinct_strata():
    records = [
        row(count=7),
        {**row(variant="计算机"), "source": "other"},
        {**row(variant="计算机"), "corpus": "fiction"},
        {**row(variant="计算机"), "release": "other"},
    ]
    out = usage_frequency.align_variant_series(
        records, roster=ROSTER, start_year=2000, end_year=2000,
        assume_compatible_exclusive_counts=True,
    )
    assert len(out) == 8
    assert all(r["year_status"] == "partial" and r["group_total_count"] is None for r in out)
    assert len({(r["source"], r["corpus"], r["release"]) for r in out}) == 4


def test_roster_rejects_canonical_collisions_without_rewriting_raw_variants():
    roster = {"fr": ["clé", "cle\u0301"]}
    rows = [row("fr", "cle\u0301", count=4)]
    with pytest.raises(ValueError, match="collision"):
        usage_frequency.align_variant_series(rows, roster=roster, start_year=2000, end_year=2000)
    result = usage_frequency.align_variant_series(
        rows, roster=roster, start_year=2000, end_year=2000, normalization="none",
    )
    assert [(r["variant"], r["match_count"]) for r in result] == [("clé", None), ("cle\u0301", 4)]
