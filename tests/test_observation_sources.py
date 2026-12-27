"""End-to-end controls for CSV provenance, declared candidates and Viewer coverage."""

import hashlib
import json
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

import ngram_dynamics as nd
from temporal_rank.__main__ import main, turning_main
from usage_frequency.cli import main as usage_main


def fixture(tmp_path):
    table = tmp_path / "pair.csv"
    table.write_bytes(("group,year,variant,frequency\nfr,2000,clé,.6\nfr,2000,clef,.4\n"
                       "fr,2001,clé,.2\nfr,2001,clef,.8\n").encode())
    url = "https://books.google.com/ngrams/json?" + urlencode(dict(
        content="clé,clef,le", year_start=2000, year_end=2001, corpus="fr", smoothing=0))
    case = dict(csv=table.name, csv_sha256=hashlib.sha256(table.read_bytes()).hexdigest(),
                corpus="fr", terms=["clé", "clef"], year_start=2000, year_end=2001, smoothing=0,
                language="fr", request_url=url, control="le", raw_sha256="1"*64,
                annual_sha256="2"*64, manifest_sha256="3"*64)
    sources = tmp_path / "sources.json"
    sources.write_text(json.dumps(dict(cases=[case])), encoding="utf8")
    return table, sources, case


def test_bound_csv_is_descriptive_and_ids_are_preserved(tmp_path, capsys):
    table, sources, case = fixture(tmp_path)
    report = nd.analyze_csv(table, sources=sources, endpoint=2001)
    assert report["csv_source"]["csv_sha256"] == case["csv_sha256"]
    assert report["csv_source"]["sources_sha256"] == hashlib.sha256(sources.read_bytes()).hexdigest()
    assert report["csv_source"]["manifest_sha256"] == case["manifest_sha256"]
    assert report["groups"][0]["comparability"]["status"] == "unknown"
    assert main([str(table), "--sources", str(sources), "--endpoint", "2001"]) == 0
    assert json.loads(capsys.readouterr().out) == report
    with pytest.raises(ValueError, match="denominator"):
        nd.analyze_csv(table, sources=sources, endpoint=2001, require_common_denominator=True)
    with pytest.raises(SystemExit):
        main([str(table), "--require-common-denominator", "--endpoint", "2001"])
    assert "denominator" in capsys.readouterr().err
    table.write_bytes(table.read_bytes().replace(b".6", b".1"))
    with pytest.raises(ValueError, match="digest"):
        nd.analyze_csv(table, sources=sources, endpoint=2001)


@pytest.mark.parametrize("change", [
    dict(terms=["clé", "other"]), dict(corpus="it"), dict(year_end=2002), dict(smoothing=True),
    dict(manifest_sha256="broken"), dict(request_url="https://example.org/"), dict(year_start=False),
    dict(control="other"), dict(terms=["clé", "clef", "extra"]),
])
def test_wrong_sidecar_cannot_relabel_observations(tmp_path, change):
    table, sources, case = fixture(tmp_path)
    sources.write_text(json.dumps(dict(cases=[dict(case, **change)])), encoding="utf8")
    with pytest.raises(ValueError):
        nd.analyze_csv(table, sources=sources, endpoint=2001)


def test_repeated_case_or_duplicate_key_is_ambiguous(tmp_path):
    table, sources, case = fixture(tmp_path)
    for text in [json.dumps(dict(cases=[case, case])), '{"cases":[],"cases":[]}']:
        sources.write_text(text, encoding="utf8")
        with pytest.raises(ValueError):
            nd.analyze_csv(table, sources=sources, endpoint=2001)


def test_pinned_source_refuses_relabelled_metadata_for_same_csv(tmp_path):
    table, sources, case = fixture(tmp_path)
    digest = hashlib.sha256(sources.read_bytes()).hexdigest()
    assert nd.analyze_csv(table, sources=sources, sources_sha256=digest, endpoint=2001)["groups"]
    sources.write_text(json.dumps(dict(cases=[dict(case, raw_sha256="6"*64)])), encoding="utf8")
    with pytest.raises(ValueError, match="sources.json digest"):
        nd.analyze_csv(table, sources=sources, sources_sha256=digest, endpoint=2001)
    with pytest.raises(ValueError, match="requires"):
        nd.analyze_csv(table, sources_sha256=digest, endpoint=2001)


def test_roster_cli_keeps_absent_and_turning_uses_same_policy(tmp_path, capsys):
    table, sources, case = fixture(tmp_path)
    plan = tmp_path / "roster.json"
    plan.write_text(json.dumps({"fr": {"variants": [*case["terms"], "autre"], "relation": "spelling"}}),
                    encoding="utf8")
    args = [str(table), "--roster", str(plan), "--start-year", "2000", "--endpoint", "2001"]
    assert main([*args, "--diagnostics", "--common-support", "leader"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["groups"][0]["relation"] == "spelling"
    assert report["groups"][0]["years"][1]["missing_variants"] == ["autre"]
    assert report["common_support"]["groups"][0]["changes"] is None
    with pytest.raises(SystemExit):
        main([*args, "--sources", str(sources)])
    assert "roster" in capsys.readouterr().err.lower()
    with pytest.raises(SystemExit):
        turning_main(args)
    assert "two" in capsys.readouterr().err.lower()
    plan.write_text(json.dumps({"fr": case["terms"]}), encoding="utf8")
    assert turning_main(args) == 0
    assert json.loads(capsys.readouterr().out)["groups"][0]["directions"]["clef"]["takeover_years"] == [2001]


def test_raw_identity_override_is_explicit(tmp_path, capsys):
    table, _, _ = fixture(tmp_path)
    table.write_bytes(table.read_bytes().replace(b"clef", "cle\u0301".encode()))
    args = [str(table), "--endpoint", "2001"]
    with pytest.raises(SystemExit):
        main(args)
    assert "NFC" in capsys.readouterr().err
    assert main([*args, "--normalization", "none"]) == 0
    raw = json.loads(capsys.readouterr().out)
    assert raw["normalization"] == "none" and len(raw["groups"][0]["variants"]) == 2
    assert turning_main([*args, "--start-year", "2000", "--normalization", "none"]) == 0
    assert json.loads(capsys.readouterr().out)["normalization"] == "none"


class Batches:
    def __init__(self, mixed, zero=False):
        self.mixed, self.zero = mixed, zero

    def get(self, url):
        labels = parse_qs(urlsplit(url).query)["content"][0].split(",")
        cached = self.mixed and labels[0] == "clé"
        series = {"clé": [.1, .2], "clef": [.2, .1], "le": [.01, 0 if self.zero else .02]}
        data = json.dumps([dict(type="NGRAM", ngram=x, timeseries=series[x]) for x in labels]).encode()
        utc = "2024-01-01T00:00:00Z" if cached else "2026-01-01T00:00:00Z"
        return data, dict(url=url, sha256=hashlib.sha256(data).hexdigest(), utc=utc,
                          cached=cached, attempts=0 if cached else 1)


@pytest.mark.parametrize("mixed,zero", [(False, False), (True, False), (False, True)])
def test_viewer_capture_policy_and_unverified_denominator(tmp_path, mixed, zero):
    folder = tmp_path / "archive"
    terms = ["cle\u0301", "clef"]
    nd.fetch(folder, terms=terms, start_year=2000, end_year=2001, corpus="fr",
             profile=nd.language_profile("fr"), batch_size=1, transport=Batches(mixed, zero))
    report = nd.analyze_viewer(folder, terms=terms, endpoint=2001)
    source = report["viewer_source"]
    assert source["acquisition"]["mixed_cache"] is mixed
    assert source["acquisition"]["zero_control_years"] == ([2001] if zero else [])
    assert source["common_count_denominator_verified"] is False
    assert source["channels"][terms[0]]["normalized"] == "clé"
    assert report["groups"][0]["comparability"]["status"] == "unknown"
    assert report["pairs"][0]["switches"] == 1
    with pytest.raises(ValueError, match="denominator"):
        nd.analyze_viewer(folder, terms=terms, endpoint=2001, require_common_denominator=True)
    if mixed or zero:
        with pytest.raises(ValueError, match="capture|control"):
            nd.analyze_viewer(folder, terms=terms, endpoint=2001, strict_capture_hours=1)
    else:
        assert nd.analyze_viewer(folder, terms=terms, endpoint=2001, strict_capture_hours=1)["groups"]
    if zero:
        assert nd.analyze_viewer(folder, terms=terms, endpoint=2000, strict_capture_hours=1)["groups"]


def test_viewer_normalized_lookup_retains_the_archived_raw_key(tmp_path, capsys):
    folder = tmp_path / "archive"
    original = "cle\u0301"
    nd.fetch(folder, terms=[original, "clef"], start_year=2000, end_year=2001, corpus="fr",
             profile=nd.language_profile("fr"), transport=Batches(False))
    plan = tmp_path / "pairs.json"
    plan.write_text(json.dumps({"orthography": {"variants": ["clé", "clef"], "relation": "spelling"}}),
                    encoding="utf8")
    args = [str(folder), "--viewer-roster", str(plan), "--pair", "orthography", "clé", "clef",
            "--endpoint", "2001", "--strict-capture-hours", "0"]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["viewer_source"]["requested_to_raw"] == {"clé": original}
    assert report["viewer_source"]["channels"][original]["normalized"] == "clé"
    assert report["groups"][0]["relation"] == "spelling"
    assert report["pairs"][0]["first"] == original
    with pytest.raises(ValueError):
        nd.analyze_viewer(folder, terms=["cle", "clef"], endpoint=2001)
    with pytest.raises(ValueError):
        nd.analyze_viewer(folder, terms=[original, "clé"], endpoint=2001)
    assert usage_main(["verify", str(folder), "--acquisition"]) == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["counts"]["rows"] == 4
    assert verified["acquisition"] == report["viewer_source"]["acquisition"]


def test_strict_capture_rejects_slow_all_fresh_batches(tmp_path):
    class Slow(Batches):
        def get(self, url):
            data, record = super().get(url)
            return data, dict(record, cached=False, attempts=1)

    folder = tmp_path / "archive"
    nd.fetch(folder, terms=["clé", "clef"], start_year=2000, end_year=2001, corpus="fr",
             profile=nd.language_profile("fr"), transport=Slow(True), batch_size=1)
    for hours in (1, -1, float("nan"), float("inf"), True):
        with pytest.raises(ValueError, match="capture"):
            nd.analyze_viewer(folder, terms=["clé", "clef"], endpoint=2001, strict_capture_hours=hours)
