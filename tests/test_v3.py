import argparse
import gzip
import hashlib
import json

import pytest

from usage_frequency import v3


def build(tmp_path, *, first=b"foo\t1800,0,0\t1802,3,2\nother\t1800,1,1\n",
          second=b"foo bar\t1801,4,2\n", bad_hash=False):
    manifests = []
    for order, data in [(1, first), (2, second)]:
        compressed = gzip.compress(data, mtime=0)
        archive = tmp_path / f"shard-{order}.gz"
        archive.write_bytes(compressed)
        totals = f" \t1800,{order * 100},8,3\t1801,{order * 100},8,3\t1802,{order * 100},8,3\t".encode()
        (tmp_path / f"totalcounts-{order}.txt").write_bytes(totals)
        manifests.append({
            "order": order, "file": archive.name, "size": len(compressed),
            "total_sha256": hashlib.sha256(totals).hexdigest(),
            "md5": "0" * 32 if bad_hash else hashlib.md5(compressed, usedforsecurity=False).hexdigest(),
        })
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifests), encoding="utf-8")
    return path


def args(tmp_path, manifest, targets, *options):
    parser = argparse.ArgumentParser()
    v3.configure(parser.add_subparsers())
    opts = [arg for key in targets for arg in ("--target", key)]
    return parser.parse_args([
        "v3", "--manifest", str(manifest), "--output", str(tmp_path / "results.json"),
        "--release", "fixture-date", "--corpus", "fixture-eng", *opts, *options,
    ])


def test_exact_keys_223_years_and_separate_denominators(tmp_path):
    manifest = build(tmp_path)
    targets_file = tmp_path / "targets.txt"
    targets_file.write_bytes(b"FOO\r\n")
    parsed = args(tmp_path, manifest, ["foo", "foo bar"], "--targets-file", str(targets_file))
    assert parsed.func(parsed) == 0
    report = json.loads(parsed.output.read_text(encoding="utf-8"))
    assert report["backend"] == "google_books_v3_compact"
    assert len(report["rows"]) == 3 * 223
    by_key = {(r["ngram"], r["year"]): r for r in report["rows"]}
    assert by_key["foo", 1800]["status"] == "reported_zero"
    assert by_key["foo", 1800]["match_count"] == 0
    assert by_key["foo", 1801]["status"] == "unreported"
    assert by_key["foo", 1801]["per_billion"] is None
    assert by_key["foo", 1802]["per_billion"] == 30_000_000
    assert by_key["foo bar", 1801]["per_billion"] == 20_000_000
    assert by_key["FOO", 1802]["status"] == "unobserved_key"
    assert by_key["FOO", 1802]["match_count"] is None
    for key in ("foo", "foo bar", "FOO"):
        assert by_key[key, 2022]["status"] == "outside_release"
    assert report["records"]["foo"]["line"] == 1
    assert report["records"]["FOO"] is None
    assert report["orders"]["1"]["shards"][0]["scanned_rows"] == 2
    assert report["orders"]["1"]["shards"][0]["digests"]["sha256"] == hashlib.sha256(
        (tmp_path / "shard-1.gz").read_bytes()
    ).hexdigest()
    with pytest.raises(ValueError, match="already exists"):
        parsed.func(parsed)


@pytest.mark.parametrize("data, error", [
    (b"foo\t1800,1,1\t1800,2,1\n", "repeated year"),
    (b"foo\t1800,1,2\n", "volume count"),
    (b"foo\t1800,4.0,1\n", "Malformed"),
    (b"foo\t1800\t2\t1\n", "Malformed"),
    (b"foo\t1800,-2,0\n", "Malformed"),
    (b"foo\t1800,101,1\n", "Invalid order-specific denominator"),
    (b"foo\t1803,1,1\n", "Invalid order-specific denominator"),
    (b"foo\t1800,0,0\nfoo\t1802,1,1\n", "Duplicate raw"),
    (b"foo\nother\t1802,1,1\n", "no year cells"),
])
def test_invalid_source_does_not_write_artifact(tmp_path, data, error):
    parsed = args(tmp_path, build(tmp_path, first=data), ["foo"])
    with pytest.raises(ValueError, match=error):
        parsed.func(parsed)
    assert not parsed.output.exists()


def test_bad_digest_and_unknown_order(tmp_path):
    manifest = build(tmp_path, bad_hash=True)
    parsed = args(tmp_path, manifest, ["foo"])
    with pytest.raises(ValueError, match="Shard digest mismatch"):
        parsed.func(parsed)
    assert not parsed.output.exists()
    with pytest.raises(ValueError, match="no supplied shard"):
        args(tmp_path, manifest, ["foo bar baz"]).func(args(tmp_path, manifest, ["foo bar baz"]))


def test_bad_totals_digest(tmp_path):
    manifest = build(tmp_path)
    (tmp_path / "totalcounts-1.txt").write_bytes(b" \t1800,1,1,1")
    parsed = args(tmp_path, manifest, ["foo"])
    with pytest.raises(ValueError, match="Totals digest mismatch"):
        parsed.func(parsed)
    assert not parsed.output.exists()
