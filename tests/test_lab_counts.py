"""Small, independent fixtures for exact v3 count projection and validation."""

import json
import runpy
from pathlib import Path

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def tool(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return runpy.run_path(str(SCRIPTS / "build_lab_counts.py"))


def test_projection_stays_sparse_and_integer_exact(tool):
    total = 2**60
    source = [
        dict(ngram=label, year=year, order=1, match_count=count, order_total=exposure)
        for year, exposure, values in [(2018, None, (None, None)), (2019, total, (0, total - 1))]
        for label, count in zip(("first", "second"), values, strict=True)
    ]
    rows = tool["project_rows"](["first", "second"], 2018, source)
    assert rows == [[2018, None, None, None], [2019, "0", str(total - 1), str(total)]]
    assert not tool["check_rows"](rows, 2018)


@pytest.mark.parametrize("rows", [
    [[2019, "01", "0", "20"]],
    [[2019, "12", "0", "10"]],
    [[2019, "0", None, None]],
    [[2019, "0", "0", "0"]],
    [[2020, "0", "0", "20"]],
    [[2019, 0, "0", "20"]],
])
def test_bad_annual_order_or_count_fails(tool, rows):
    with pytest.raises(ValueError):
        tool["check_rows"](rows, 2019)


def manifest():
    base = "https://storage.googleapis.com/books/ngrams/books/20200217/chi_sim/"
    name = "1-00000-of-00001.gz"
    return dict(corpus="zh", release="20200217", order=1, file=name, url=base + name,
                sha256="1" * 64, generation="123", md5="2" * 32, size=70,
                total_file="totalcounts-1", total_sha256="3" * 64, total_md5="4" * 32,
                total_url=base + "totalcounts-1", total_generation="124", total_size=5,
                index_url=base + "chi_sim-1-ngrams_exports.html", index_sha256="5" * 64)


def test_invalid_manifest_provenance(tool):
    read = tool["manifest_entry"]
    expect = manifest()
    assert read(json.dumps([expect]).encode(), "zh") == expect
    for field, value in (("corpus", "en"), ("order", 2), ("release", "20120701"), ("size", True),
                         ("file", "../shard.gz"), ("url", "https://example.test/shard"),
                         ("total_md5", "abc"), ("index_url", expect["url"])):
        with pytest.raises(ValueError):
            read(json.dumps([{**expect, field: value}]).encode(), "zh")


def test_public_digest_rejects_valid_looking_tampering(tool, monkeypatch):
    payload = {"schema": "language-counts/1", "series": [{"rows": [[2019, "1", "2", "10"]]}]}
    raw = tool["render"](payload)
    namespace = tool["decode"].__globals__
    monkeypatch.setitem(namespace, "COUNTS_SHA256", tool["sha"](raw))
    assert tool["decode"](raw) == payload
    with pytest.raises(ValueError, match="digest"):
        tool["decode"](raw.replace(b'"1","2"', b'"2","2"'))



def test_end_to_end_raw_replay_preserves_zero_and_rejects_a_tampered_total(tool, monkeypatch, tmp_path):
    import gzip
    import hashlib

    public = tmp_path / "public"
    public.mkdir()
    archive = tmp_path / "raw"
    archive.mkdir()
    folder = archive / "chi_sim"
    folder.mkdir()
    corpus, _, start, *terms = tool["CASES"]["zh-CN"]
    total_data = (" " + "".join(f"\t{year},100,4,4" for year in range(start, 2020))).encode()
    # The second term has a returned zero. A later untouched year is still unknown.
    payload = f"{terms[0]}\t{start},9,1\n{terms[1]}\t{start},0,0\n".encode()
    compressed = gzip.compress(payload, mtime=0)
    index_data = b"pinned local index fixture\n"
    entry = manifest()
    entry.update(sha256=tool["sha"](compressed), md5=hashlib.md5(compressed, usedforsecurity=False).hexdigest(),
                 total_sha256=tool["sha"](total_data), total_md5=hashlib.md5(total_data, usedforsecurity=False).hexdigest(),
                 index_sha256=tool["sha"](index_data), size=len(compressed), total_size=len(total_data))
    raw = json.dumps([entry]).encode()
    (folder / "manifest.json").write_bytes(raw)
    (public / f"{corpus}.json").write_bytes(raw)
    (folder / entry["file"]).write_bytes(compressed)
    (folder / entry["total_file"]).write_bytes(total_data)
    (archive / "chi_sim.html").write_bytes(index_data)
    monkeypatch.setitem(tool["replay_one"].__globals__, "SOURCE_DIR", public)
    result = tool["replay_one"](archive, "zh-CN")
    assert result["denominator"] == "verified"
    assert result["rows"][0] == [1970, "9", "0", "100"]
    assert result["rows"][-1] == [2019, None, None, "100"]
    (folder / entry["total_file"]).write_bytes(total_data.replace(b",100,", b",200,"))
    with pytest.raises(ValueError, match="Totals metadata mismatch"):
        tool["replay_one"](archive, "zh-CN")
