"""Synthetic exact-value and provenance controls for the seasons exporter."""

import runpy
from pathlib import Path

import pytest


@pytest.fixture
def exporter(monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    return runpy.run_path(str(scripts / "build_seasons.py"))


def test_corpus_and_edition_labels_have_fixed_distinct_bounds(exporter):
    current = exporter["season_spec"]("zh-CN", "current")
    previous = exporter["season_spec"]("zh-CN", "2019")
    oldest = exporter["season_spec"]("zh-CN", "2012")
    assert (current["code"], current["start"], current["end"]) == ("zh", 1970, 2022)
    assert (previous["code"], previous["end"]) == ("zh-2019", 2019)
    assert (oldest["code"], oldest["end"]) == ("zh-2012", 2008)
    assert previous["request"][0] == current["terms"][0] + ":chi_sim_2019"
    assert oldest["request"][-1] == current["control"] + ":chi_sim_2012"


def test_original_zero_missing_and_decimal_text_survive_the_public_projection(exporter, monkeypatch):
    record = {"language": "en", "corpus": "en", "edition": "2012",
              "terms": ["spring", "summer", "autumn", "winter"], "rows": [[1970, "0", None, ".10", "9e-7"]]}
    payload = {"series": [record]}
    csv = exporter["render_csv"](payload)
    assert csv == (b"group,year,variant,frequency\n"
                   b"en/2012,1970,spring,0\nen/2012,1970,summer,\n"
                   b"en/2012,1970,autumn,.10\nen/2012,1970,winter,9e-7\n")
    rendered = exporter["render_js"](payload)
    monkeypatch.setitem(exporter["decode"].__globals__, "JS_SHA256", exporter["sha"](rendered))
    assert exporter["decode"](rendered) == payload
    with pytest.raises(ValueError, match="digest"):
        exporter["decode"](rendered.replace(b"9e-7", b"8e-7"))


def test_wrong_capture_version_or_order_rejects_request(exporter):
    spec = exporter["season_spec"]("de", "2019")
    from urllib.parse import urlencode

    expected = dict(content=",".join(spec["request"]), corpus="de", year_start=1970, year_end=2019, smoothing=0)
    root = "https://books.google.com/ngrams/json?"
    exporter["check_request"](root + urlencode(expected), "de", spec["request"], 1970, 2019)
    for wrong in (dict(corpus="en"), dict(year_end=2008), dict(smoothing=1),
                  dict(content=",".join(reversed(spec["request"])))):
        with pytest.raises(ValueError, match="Viewer request"):
            exporter["check_request"](root + urlencode(expected | wrong), "de", spec["request"], 1970, 2019)



def test_synthetic_archived_season_preserves_reported_zero_and_unreturned_term(exporter, tmp_path):
    import hashlib
    import json
    from urllib.parse import parse_qs, urlsplit

    spec = exporter["season_spec"]("en", "2012")

    class Fixture:
        def get(self, url):
            request = parse_qs(urlsplit(url).query)
            labels = request["content"][0].split(",")
            assert labels == spec["request"]
            raw = json.dumps([
                dict(type="NGRAM", ngram=label, timeseries=[0 if i == 0 else 0.25] * 39)
                for i, label in enumerate(labels) if i != 3
            ]).encode()
            return raw, {
                "url": url, "sha256": hashlib.sha256(raw).hexdigest(), "cached": False,
                "attempts": 1, "utc": "2026-01-01T00:00:00Z",
            }

    directory = tmp_path / "en-2012"
    exporter["fetch"](directory, terms=spec["terms"], start_year=1970, end_year=2008,
                      corpus="en-2012", control="the",
                      profile=exporter["language_profile"]("en-2012"), transport=Fixture())
    rows, source = exporter["archive_capture"](directory, spec)
    assert rows[0] == [1970, "0", "0.25", "0.25", None]
    assert rows[-1] == [2008, "0", "0.25", "0.25", None]
    assert source["request_control"] == "the:eng_2012"
    ledger = directory / "annual.csv"
    ledger.write_bytes(ledger.read_bytes().replace(b"0.25", b"0.50", 1))
    with pytest.raises(ValueError, match="annual"):
        exporter["archive_capture"](directory, spec)
