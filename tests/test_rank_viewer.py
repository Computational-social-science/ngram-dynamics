import csv
import hashlib
import json
import sys

import pytest

from temporal_rank.__main__ import main
from temporal_rank.viewer import analyze_viewer


def test_verified_viewer_cli_maps_three_primary_channels(exported_run, capsys):
    assert main([str(exported_run), "--viewer-family", "over+correction",
                 "--endpoint", "2002", "--diagnostics"]) == 0
    report = json.loads(capsys.readouterr().out)
    group, = report["groups"]
    assert group["variants"] == ["over correction", "over-correction", "overcorrection"]
    assert [year["status"] for year in group["years"]] == ["zero", "ranked", "ranked"]
    assert group["years"][0]["fractions"]["overcorrection"] == "0"
    assert group["years"][1]["fractions"]["overcorrection"] == "1E-40"
    assert group["years"][1]["ranks"][0]["variant"] == "over correction"
    assert group["years"][2]["ranks"][0]["variant"] == "overcorrection"
    assert report["diagnostics"]["groups"][0]["leader_changes"]["changes"] == 1
    source = report["viewer_source"]
    assert source["manifest_sha256"] == hashlib.sha256((exported_run / "manifest.json").read_bytes()).hexdigest()
    assert source["units"] == "fraction_by_query_order" and source["corpus"] == "en"
    assert (source["start_year"], source["end_year"], source["smoothing"]) == (2000, 2002, 0)
    assert source["channels"]["hyphen"]["expression"] == "[over - correction]"
    assert source["channels"]["hyphen"]["label"] == "over - correction"
    with (exported_run / "annual.csv").open(newline="", encoding="utf-8") as stream:
        row = next(row for row in csv.DictReader(stream) if row["channel"] == "hyphen")
    assert source["channels"]["hyphen"]["response_sha256"] == row["response_sha256"]


def test_viewer_missing_primary_channel_and_inclusive_window(exported_run):
    report = analyze_viewer(exported_run, family="film+maker", start_year=2001, endpoint=2001)
    group, = report["groups"]
    year, = group["years"]
    assert year["year"] == 2001 and year["status"] == "missing"
    assert year["missing_variants"] == ["film-maker"] and year["zero_variants"] == []
    assert year["fractions"]["film-maker"] is None
    assert sum(pair["ordered_years"] for pair in report["pairs"]) == 1


def test_viewer_rejects_unknown_family_wrong_units_and_outside_calendar(exported_run):
    with pytest.raises(ValueError, match="not declared"):
        analyze_viewer(exported_run, family="word", endpoint=2002)
    for options in (dict(endpoint=2003), dict(start_year=1999, endpoint=2002), dict(endpoint=1999)):
        with pytest.raises(ValueError, match="within the verified calendar"):
            analyze_viewer(exported_run, family="over+correction", **options)
    path = exported_run / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["config"]["units"] = "per_billion"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Cannot verify usage-frequency Viewer run: Invalid scale"):
        analyze_viewer(exported_run, family="over+correction", endpoint=2002)


def test_viewer_cli_rejects_corrupt_archive(exported_run, capsys):
    for path in (exported_run / "raw").glob("*.json"):
        path.write_bytes(b"corrupt")
    with pytest.raises(SystemExit) as error:
        main([str(exported_run), "--viewer-family", "over+correction", "--endpoint", "2002"])
    assert error.value.code == 2
    assert "Cannot verify usage-frequency Viewer run: URL or response digest mismatch" in capsys.readouterr().err


def test_viewer_cli_explains_missing_dependency(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "usage_frequency", None)
    with pytest.raises(SystemExit) as error:
        main(["unused", "--viewer-family", "over+correction", "--endpoint", "2002"])
    assert error.value.code == 2
    assert "requires the usage-frequency package" in capsys.readouterr().err


def test_viewer_ranking_preserves_nearly_equal_provider_decimals(tmp_path):
    from usage_frequency import fetch

    class PrecisionViewer:
        def get(self, url):
            raw = (b'[{"type":"NGRAM","ngram":"icecream","timeseries":[0.123456789012345679]},'
                   b'{"type":"NGRAM","ngram":"ice - cream","timeseries":[0.123456789012345678]},'
                   b'{"type":"NGRAM","ngram":"ice cream","timeseries":[1e-400]},'
                   b'{"type":"NGRAM","ngram":"the","timeseries":[0.02]}]')
            return raw, dict(url=url, sha256=hashlib.sha256(raw).hexdigest(),
                             utc="2026-12-15T00:00:00Z", cached=False, attempts=1)

    run = tmp_path / "run"
    fetch(run, families=["ice+cream"], start_year=2022, transport=PrecisionViewer())
    report = analyze_viewer(run, family="ice+cream", endpoint=2022)
    year, = report["groups"][0]["years"]
    assert year["status"] == "ranked"
    assert [row["variant"] for row in year["ranks"]] == ["icecream", "ice-cream", "ice cream"]
    assert year["fractions"]["ice cream"] == "1E-400"
