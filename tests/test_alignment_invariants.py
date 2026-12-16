import csv
import gzip
import hashlib
import json

import pytest

from usage_frequency import align_trivariant_series, load_observations
from usage_frequency.align import write_aligned_csv
from usage_frequency.cli import main


SPELLINGS = {"closed": "icecream", "hyphenated": "ice-cream", "open": "ice cream"}


def row(year, variant, count, **details):
    return dict(
        canonical_key="icecream",
        variant_form=SPELLINGS[variant],
        variant_type=variant,
        year=year,
        match_count=count,
        source="fixture",
        corpus="english",
        release="snapshot-a",
    ) | details


def test_rare_certified_count_survives_alignment_and_csv(tmp_path):
    observations = [row(2022, "closed", 10**12 - 1), row(2022, "hyphenated", 1), row(2022, "open", 0)]
    data, = align_trivariant_series(observations, 2022, 2022, assume_compatible_exclusive_counts=True)
    assert data["hyphenated_share"] == 1e-12
    assert data["open_share"] == 0
    assert data["closed_share"] < 1
    export = tmp_path / "shares.csv"
    write_aligned_csv([data], export)
    with export.open(encoding="utf-8", newline="") as stream:
        stored, = csv.DictReader(stream)
    assert float(stored["hyphenated_share"]) == 1e-12


def test_unrepresentable_certified_share_cannot_turn_into_a_zero():
    observations = [row(2022, "closed", 10**400), row(2022, "hyphenated", 1), row(2022, "open", 0)]
    with pytest.raises(ValueError, match="floating-point range"):
        align_trivariant_series(observations, 2022, 2022, assume_compatible_exclusive_counts=True)


@pytest.mark.parametrize("flag", ["0", "False", 0, 1, None, []])
def test_only_a_boolean_can_certify_compatible_counts(flag):
    observations = [row(2022, variant, 1) for variant in SPELLINGS]
    with pytest.raises(ValueError, match="boolean"):
        align_trivariant_series(observations, 2022, 2022, assume_compatible_exclusive_counts=flag)


@pytest.mark.parametrize("certified", [False, True])
def test_alignment_keeps_partial_bounds_and_release_boundary(certified):
    observations = [
        row(2018, "closed", 0),
        row(2018, "open", 12, volume_count=8),
        row(2019, "closed", 9),
        row(2019, "hyphenated", 3),
        row(2019, "open", 0),
    ]
    opening, partial, complete, after_release = align_trivariant_series(
        reversed(observations), 2017, 2020, available_start_year=2017,
        available_end_year=2019, assume_compatible_exclusive_counts=certified,
    )
    assert [r["year"] for r in (opening, partial, complete, after_release)] == [2017, 2018, 2019, 2020]
    assert opening["year_status"] == "missing"
    assert after_release["year_status"] == "unavailable"
    for empty_year, expected_status in ((opening, "missing"), (after_release, "unavailable")):
        assert all(empty_year[f"{variant}_count"] is None for variant in SPELLINGS)
        assert all(empty_year[f"{variant}_status"] == expected_status for variant in SPELLINGS)
        assert empty_year["total_count"] is None
    assert partial["year_status"] == "partial"
    assert (partial["closed_status"], partial["closed_count"]) == ("explicit_zero", 0)
    assert (partial["hyphenated_status"], partial["hyphenated_count"]) == ("missing", None)
    assert (partial["open_status"], partial["open_count"], partial["open_vol"]) == ("observed", 12, 8)
    assert (partial["active_variant_count_lower"], partial["active_variant_count_upper"]) == (1, 2)
    assert partial["active_variant_count"] is None and partial["total_count"] is None
    assert complete["year_status"] == "complete" and complete["active_variant_count"] == 2
    assert complete["active_variant_count_lower"] == complete["active_variant_count_upper"] == 2
    assert complete["total_count"] == (12 if certified else None)
    shares = tuple(complete[f"{variant}_share"] for variant in SPELLINGS)
    assert shares == ((.75, .25, 0.) if certified else (None, None, None))


def test_empty_counts_have_no_relative_shares_and_boundaries_are_inclusive():
    observations = [row(year, variant, 0) for year in (1800, 2022) for variant in SPELLINGS]
    results = align_trivariant_series(observations, assume_compatible_exclusive_counts=True)
    assert len(results) == 223
    assert (results[0]["year"], results[-1]["year"]) == (1800, 2022)
    for boundary in (results[0], results[-1]):
        assert boundary["year_status"] == "complete"
        assert boundary["total_count"] == boundary["active_variant_count"] == 0
        assert all(boundary[f"{variant}_share"] is None for variant in SPELLINGS)


def test_alignment_never_pools_source_corpus_or_release():
    observations = [
        row(2019, "closed", 5),
        row(2019, "closed", 8, source="another-fixture"),
        row(2019, "open", 13, corpus="fiction"),
        row(2019, "hyphenated", 21, release="snapshot-b"),
    ]
    results = align_trivariant_series(observations, 2019, 2019, assume_compatible_exclusive_counts=True)
    groups = {
        (r["source"], r["corpus"], r["release"]):
        (r["closed_count"], r["hyphenated_count"], r["open_count"])
        for r in results
    }
    assert groups == {
        ("fixture", "english", "snapshot-a"): (5, None, None),
        ("another-fixture", "english", "snapshot-a"): (8, None, None),
        ("fixture", "fiction", "snapshot-a"): (None, None, 13),
        ("fixture", "english", "snapshot-b"): (None, 21, None),
    }
    assert all(r["year_status"] == "partial" and r["total_count"] is None for r in results)


@pytest.mark.parametrize(
    ("observations", "message"),
    [
        ([row(2019, "closed", 0), row(2019, "closed", 0)], "Duplicate observation"),
        ([row(2020, "open", 0)], "outside declared source availability"),
        ([row(2019, "open", None, observation_status="explicit_zero")], "Inconsistent observation_status"),
        ([row(2019, "open", 2, volume_count=3)], "volume_count exceeds match_count"),
        ([row(2019, "open", True)], "nonnegative integer"),
        ([row(2019, "open", 3), row(2019, "hyphenated", 3, variant_form="icec-ream")],
         "split at different positions"),
    ],
)
def test_alignment_rejects_impossible_or_duplicate_observations(observations, message):
    with pytest.raises(ValueError, match=message):
        align_trivariant_series(observations, 2018, 2020, available_end_year=2019)


@pytest.mark.parametrize(
    ("suffix", "content", "message"),
    [
        (".csv", "canonical_key,variant_form,variant_type,year,match_count,source\n"
                 "icecream,icecream,closed,2019,3\n", "unexpected field count"),
        (".csv", "canonical_key,variant_form,variant_type,year,match_count,source\n"
                 "icecream,icecream,closed,2019,3,fixture,extra\n", "unexpected field count"),
        (".jsonl", '{"year":2018,"year":2019}\n', "Duplicate JSON field"),
    ],
)
def test_alignment_reader_rejects_malformed_csv_and_json(suffix, content, message, tmp_path):
    source = tmp_path / f"observations{suffix}"
    source.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_observations(source)


@pytest.mark.parametrize("status", [False, True, 0, 1, 0.0, [], ["observed"], {}, {"status": "observed"}])
def test_alignment_reader_rejects_nonstring_status(tmp_path, status):
    source = tmp_path / "counts.jsonl"
    source.write_text(json.dumps(row(2019, "closed", 3, observation_status=status)) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="observation_status"):
        load_observations(source)


@pytest.mark.parametrize("omitted", [{}, {"observation_status": None}, {"observation_status": ""}])
def test_alignment_reader_infers_status_only_for_omitted_values(tmp_path, omitted):
    source = tmp_path / "counts.jsonl"
    source.write_text("".join(json.dumps(row(2019, variant, count, **omitted)) + "\n"
                              for variant, count in (("closed", 2), ("hyphenated", 0), ("open", None))),
                      encoding="utf-8")
    assert [entry["observation_status"] for entry in load_observations(source)] == [
        "observed", "explicit_zero", "missing",
    ]


def pinned_shard(directory, order, rows, totals, *, damage=None):
    shard = gzip.compress(rows, mtime=0)
    if damage == "truncated":
        shard = shard[:-8]
    elif damage == "invalid_deflate":
        # The gzip header stays intact. BTYPE 3 is reserved by DEFLATE.
        shard = shard[:10] + b"\x07" + shard[11:]
    shard_file = directory / f"shard-{order}.gz"
    shard_file.write_bytes(shard)
    totals_file = directory / f"totalcounts-{order}.txt"
    totals_file.write_bytes(totals)
    return dict(order=order, file=shard_file.name, size=len(shard), sha256=hashlib.sha256(shard).hexdigest(),
                total_sha256=hashlib.sha256(totals).hexdigest())


def v3_args(tmp_path, records, targets):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(records), encoding="utf-8")
    output = tmp_path / "counts.json"
    options = [part for target in targets for part in ("--target", target)]
    return (["v3", "--manifest", str(manifest), "--start-year", "2017", "--end-year", "2020",
             "--release", "fixture-v3", "--corpus", "fixture-en", "--output", str(output), *options], output)


def test_v3_grid_distinguishes_missingness_and_order_specific_coverage(tmp_path):
    unigram = pinned_shard(tmp_path, 1, b"icecream\t2018,0,0\n",
                           b" \t2018,100,20,5\t2019,100,20,5\t")
    bigram = pinned_shard(tmp_path, 2, b"ice cream\t2018,2,1\t2020,3,2\n",
                          b" \t2018,200,20,5\t2019,200,20,5\t2020,300,20,5\t")
    args, output = v3_args(tmp_path, [unigram, bigram], ["icecream", "ice cream", "missing"])
    assert main(args) == 0
    rows = json.loads(output.read_text(encoding="utf-8"))["rows"]
    values = {(r["ngram"], r["year"]): (r["status"], r["match_count"], r["per_billion"]) for r in rows}
    assert values == {
        ("icecream", 2017): ("outside_release", None, None),
        ("icecream", 2018): ("reported_zero", 0, 0.0),
        ("icecream", 2019): ("unreported", None, None),
        ("icecream", 2020): ("outside_release", None, None),
        ("ice cream", 2017): ("outside_release", None, None),
        ("ice cream", 2018): ("positive", 2, 10_000_000.0),
        ("ice cream", 2019): ("unreported", None, None),
        ("ice cream", 2020): ("positive", 3, 10_000_000.0),
        ("missing", 2017): ("outside_release", None, None),
        ("missing", 2018): ("unobserved_key", None, None),
        ("missing", 2019): ("unobserved_key", None, None),
        ("missing", 2020): ("outside_release", None, None),
    }


def test_v3_target_cannot_exceed_total_volumes(tmp_path, capsys):
    shard = pinned_shard(tmp_path, 1, b"icecream\t2018,6,4\n", b" \t2018,100,20,3\t")
    args, output = v3_args(tmp_path, [shard], ["icecream"])
    with pytest.raises(SystemExit) as failed:
        main(args)
    assert failed.value.code == 2
    assert "total volume count" in capsys.readouterr().err
    assert not output.exists()


def test_fetch_rejects_a_truncated_input_before_any_request(tmp_path, monkeypatch, capsys):
    path = tmp_path / "queries.csv"
    path.write_text("term,source\nicecream\n", encoding="utf8")
    monkeypatch.setattr("usage_frequency.cli.fetch", lambda *a, **kwargs: pytest.fail("started retrieval"))
    with pytest.raises(SystemExit) as failed:
        main(["fetch", "--input", str(path), "--output", str(tmp_path / "out")])
    assert failed.value.code == 2
    assert "row 2" in capsys.readouterr().err


@pytest.mark.parametrize("damage", ["truncated", "invalid_deflate"])
def test_v3_damaged_pinned_gzip_reports_cli_error(tmp_path, capsys, damage):
    shard = pinned_shard(tmp_path, 1, b"icecream\t2018,0,0\n",
                         b" \t2018,10,2,1\t", damage=damage)
    args, output = v3_args(tmp_path, [shard], ["icecream"])
    with pytest.raises(SystemExit) as failed:
        main(args)
    assert failed.value.code == 2
    assert "usage-frequency: Invalid gzip shard: shard-1.gz" in capsys.readouterr().err
    assert not output.exists()
