"""Injected Viewer responses. These data test transport semantics only."""

import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from ngram_dynamics import analyze_viewer, fetch, language_profile, verify
from temporal_rank.__main__ import main
from usage_frequency.cli import main as usage_main
from usage_frequency import Transport


class Local:
    def get(self, url, **kwargs):
        params = parse_qs(urlsplit(url).query)
        labels = [term.strip("[]") for term in params["content"][0].split(",")]
        raw = json.dumps([dict(ngram=label, type="NGRAM", timeseries=[(i+1)/100, (10-i)/100])
                          for i, label in enumerate(labels) if label != "absent"]).encode()
        return raw, dict(url=url, sha256=hashlib.sha256(raw).hexdigest(), utc="2026-01-01T00:00:00Z",
                         cached=False, attempts=1)


@pytest.mark.parametrize("corpus,control,terms", [
    ("en-US", "the", ["toward", "towards"]), ("en-GB", "the", ["color", "colour"]),
    ("en-fiction", "the", ["Toward", "toward"]), ("en", "the", ["film-maker", "filmmaker"]),
    ("zh", "的", ["电脑", "计算机"]), ("fr", "le", ["cle\u0301", "clef"]),
    ("de", "der", ["Straße", "Strasse"]), ("es", "el", ["solo", "sólo"]),
    ("it", "il", ["l’acqua", "l'acqua"]), ("ru", "и", ["все", "всё"]),
    ("iw", "של", ["סֵפֶר", "ספר"]),
])
def test_corpus_profile_replays_and_preserves_input(tmp_path, corpus, control, terms):
    folder = tmp_path / "run"
    profile = language_profile(corpus)
    assert profile.control == control
    assert profile.language == {"iw": "he"}.get(corpus, corpus.split("-")[0])
    fetch(folder, terms=terms, corpus=corpus, start_year=2021, profile=profile, transport=Local())
    assert verify(folder)["rows"] == 4
    report = analyze_viewer(folder, terms=terms, endpoint=2022, rank_evidence=True)
    assert report["viewer_source"]["profile"] == profile.as_dict()
    assert report["viewer_source"]["control"] == control
    assert report["groups"][0]["variants"] == sorted(terms)
    assert report["groups"][0]["rank_evidence"]["positive_only"]["leader"]["adjacent_changes"] == 1
    if corpus == "fr":
        assert report["viewer_source"]["channels"][terms[0]]["label"] == "clé"
    if corpus == "zh":
        assert set(report["viewer_source"]["channels"]) == set(terms)


@pytest.mark.parametrize("terms", [["clé", "cle\u0301"], ["a-b", "a‑b"], ["[a - b]", "a-b"],
                                   ["\u0301ab"], ["word*"], ["a\u200bb"], ["one,two"]])
def test_collisions_and_invalid_syntax_stop_before_transport(tmp_path, terms):
    with pytest.raises(ValueError):
        fetch(tmp_path / "reject", terms=terms, corpus="fr", start_year=2021,
              profile=language_profile("fr", hyphens="ascii"), transport=object())


def test_profile_validation_and_tamper(tmp_path):
    folder = tmp_path / "run"
    with pytest.raises(ValueError, match="does not match"):
        fetch(folder, terms=["cat"], profile=language_profile("zh"), transport=object())
    with pytest.raises(ValueError, match="explicit literal"):
        fetch(folder, corpus="zh", families=["电+脑"], profile=language_profile("zh"), transport=object())
    fetch(folder, corpus="fr", terms=["cle\u0301", "clef"], start_year=2021, transport=Local(),
          profile=language_profile("fr", normalization="none"))
    path = folder / "manifest.json"
    meta = json.loads(path.read_bytes())
    assert meta["config"]["profile"]["normalization"] == "none"
    meta["config"]["profile"]["normalization"] = "NFC"
    path.write_text(json.dumps(meta), encoding="utf8")
    with pytest.raises(ValueError, match="URL"):
        verify(folder)


def test_named_groups_share_one_snapshot_and_preserve_missing(tmp_path, monkeypatch):
    import usage_frequency
    path = tmp_path / "archive"
    fetch(path, terms=["toward", "towards", "color", "colour", "absent"],
          corpus="en-GB", start_year=2021, transport=Local())
    calls = []
    def checked(directory):
        calls.append(directory)
        return verify(directory)
    monkeypatch.setattr(usage_frequency, "verify", checked)
    terms = {"preposition": ["toward", "towards"], "spelling": ["color", "colour"],
             "partial": ["color", "absent"]}
    report = analyze_viewer(path, terms=terms, endpoint=2022, pairs=[("preposition", "toward", "towards")])
    assert calls == [path] and len(report["pairs"]) == 1
    assert report["groups"][0]["years"][0]["missing_variants"] == ["absent"]
    assert report["viewer_source"]["term_groups"] == terms
    for invalid in ([], ["toward", "toward"], ["toward", "undeclared"], "toward"):
        with pytest.raises(ValueError):
            analyze_viewer(path, terms=invalid, endpoint=2022)


def test_cli_profiles_and_term_replay(tmp_path, monkeypatch, capsys):
    path = tmp_path / "archive"
    monkeypatch.setattr(Transport, "get", Local.get)
    assert usage_main(["fetch", "--corpus", "fr", "--profile", "--hyphens", "ascii",
                       "--term", "arc‑en‑ciel", "--term", "arc", "--start-year", "2021",
                       "--output", str(path)]) == 0
    capsys.readouterr()
    args = [str(path), "--viewer-terms", "arc‑en‑ciel", "arc", "--endpoint", "2022",
            "--rank-evidence", "--no-pairs", "--log-floor"]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    source = report["viewer_source"]
    assert source["channels"]["arc‑en‑ciel"]["label"] == "arc - en - ciel"
    assert source["common_count_denominator_verified"] is False and report["pairs"] == []
    assert "log_floor" in report
    with pytest.raises(SystemExit):
        main(args + ["--viewer-family", "x+y"])
