import gzip
import hashlib
import json

import pytest

from temporal_rank.counts import analyze_v3
from temporal_rank.__main__ import main


def pinned(tmp_path, *, declarations=None, missing_total=False):
    huge = 2**60
    entries = []
    for order, rows, total_counts in [
        (1, {"a": [(2000, huge - 1), (2001, 0)], "b": [(2000, huge), (2001, 7)],
             "partial": [(2000, 4)]}, [2 * huge, 2 * huge]),
        (2, {"two words": [(2000, huge), (2001, 8)]}, [4 * huge, 4 * huge]),
    ]:
        shard = tmp_path / f"shard-{order}.gz"
        compact = "".join(key + "".join(f"\t{year},{count},{int(count > 0)}" for year, count in cells) + "\n"
                          for key, cells in rows.items()).encode()
        shard.write_bytes(gzip.compress(compact, mtime=0))
        totals = tmp_path / f"totalcounts-{order}.txt"
        totals.write_bytes((" " + "".join(f"\t{year},{value},3,2" for year, value
                            in enumerate(total_counts, 2000) if not (missing_total and year == 2001))
                           + "\t").encode())
        entries.append(dict(order=order, file=shard.name, sha256=hashlib.sha256(shard.read_bytes()).hexdigest(),
                            total_sha256=hashlib.sha256(totals.read_bytes()).hexdigest(),
                            **(declarations or {})))
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(entries), encoding="utf8")
    return manifest


def run(manifest, roster, **options):
    return analyze_v3(manifest, corpus="example", release="sealed", roster=roster,
                      start_year=2000, endpoint=2001, **options)


def test_same_order_near_tie_and_zero(tmp_path):
    manifest = pinned(tmp_path, declarations={"corpus": "example", "release": "sealed"})
    report = run(manifest, {"sample": {"variants": ["a", "b"], "relation": "spelling"}})
    group, = report["groups"]
    assert group["comparability"]["status"] == "verified"
    assert group["comparability"]["orders"] == {"a": 1, "b": 1}
    assert group["relation"] == "spelling"
    assert group["years"][0]["ranks"][0]["variant"] == "b"
    assert group["years"][1]["status"] == "zero"
    source = report["count_source"]
    assert source["manifest_sha256"] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert source["records"]["a"]["line"] == 1
    by_cell = {(row["ngram"], row["year"]): row for row in source["rows"]}
    assert by_cell["a", 2000]["match_count"] == 2**60 - 1
    assert by_cell["a", 2001]["status"] == "reported_zero"
    assert by_cell["a", 2001]["order_total"] == 2**61
    assert all("per_billion" not in row for row in source["rows"])


def test_mixed_same_counts_have_different_exposures(tmp_path):
    report = run(pinned(tmp_path), {"sample": ["b", "two words"]})
    group, = report["groups"]
    assert group["comparability"]["status"] == "mismatch"
    assert group["comparability"]["orders"] == {"b": 1, "two words": 2}
    assert group["years"][0]["ranks"][0]["variant"] == "b"
    evidence = {(r["ngram"], r["year"]): r for r in report["count_source"]["rows"]}
    assert evidence["b", 2000]["match_count"] == evidence["two words", 2000]["match_count"]
    assert evidence["b", 2000]["order_total"] * 2 == evidence["two words", 2000]["order_total"]


def test_unknown_key_and_unreported_cell_are_not_zeros(tmp_path):
    report = run(pinned(tmp_path), {"sample": ["partial", "never"]})
    group, = report["groups"]
    assert group["comparability"]["status"] == "unknown"
    assert group["comparability"]["orders"] == {"never": None, "partial": 1}
    evidence = {(r["ngram"], r["year"]): r for r in report["count_source"]["rows"]}
    assert evidence["never", 2000]["status"] == "unobserved_key"
    assert evidence["partial", 2001]["status"] == "unreported"
    assert evidence["never", 2000]["match_count"] is evidence["partial", 2001]["match_count"] is None
    assert all(year["ranks"] is None for year in group["years"])


def test_tampered_pin_and_conflicting_source_declaration(tmp_path):
    manifest = pinned(tmp_path, declarations={"corpus": "different"})
    with pytest.raises(ValueError, match="corpus"):
        run(manifest, {"sample": ["a", "b"]})
    manifest = pinned(tmp_path)
    (tmp_path / "totalcounts-1.txt").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="Totals digest mismatch"):
        run(manifest, {"sample": ["a", "b"]})
    manifest = pinned(tmp_path)
    (tmp_path / "shard-1.gz").write_bytes(gzip.compress(b"a\t2000,1,1\n"))
    with pytest.raises(ValueError, match="Shard digest mismatch"):
        run(manifest, {"sample": ["a", "b"]})


def test_missing_exposure_disallows_verification(tmp_path):
    p = pinned(tmp_path)
    report = analyze_v3(p, corpus="example", release="sealed", roster={"sample": ["a", "b"]},
                        start_year=2000, endpoint=2002)
    assert report["groups"][0]["comparability"]["status"] == "unknown"
    assert report["count_source"]["rows"][-1]["status"] == "outside_release"



def test_mismatch_takes_precedence_over_unknown_exact_key(tmp_path):
    group, = run(pinned(tmp_path), {"sample": ["b", "two words", "never"]})["groups"]
    assert group["comparability"]["status"] == "mismatch"
    assert group["comparability"]["orders"] == {"b": 1, "two words": 2, "never": None}


def test_manifest_missing_requested_order_is_invalid(tmp_path):
    with pytest.raises(ValueError, match="no supplied shard"):
        run(pinned(tmp_path), {"sample": ["b", "one two three"]})



def test_strict_gate_on_pinned_counts(tmp_path):
    manifest = pinned(tmp_path)
    assert run(manifest, {"sample": ["a", "b"]}, require_common_denominator=True)["groups"]
    for labels in (["b", "two words"], ["a", "never"]):
        with pytest.raises(ValueError):
            run(manifest, {"sample": labels}, require_common_denominator=True)


def test_cli_strict_gate_checks_pins_roster_and_source_type(tmp_path, capsys):
    manifest = pinned(tmp_path)
    roster = tmp_path / "roster.json"
    roster.write_text(json.dumps({"sample": ["a", "b"]}), encoding="utf8")
    options = [str(manifest), "--v3", "--corpus", "example", "--release", "sealed",
               "--start-year", "2000", "--endpoint", "2001", "--require-common-denominator"]
    args = [*options, "--roster", str(roster)]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == run(manifest, {"sample": ["a", "b"]})
    roster.write_text(json.dumps({"sample": ["a", "two words"]}), encoding="utf8")
    for invalid, reason in [(args, "denominator not verified"), (options, "--v3 requires --roster"),
                            ([*args, "--sources", str(manifest)], "--sources requires CSV")]:
        with pytest.raises(SystemExit) as exc:
            main(invalid)
        assert exc.value.code == 2
        captured = capsys.readouterr()
        assert reason in captured.err
        assert not captured.out
