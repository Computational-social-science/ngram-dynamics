import json
from urllib.parse import parse_qs, urlsplit

import pytest

from ngram_dynamics.panel import read_pairs
from temporal_rank import revisions
from temporal_rank.revisions import compare_editions
from usage_frequency.profiles import language_profile
from usage_frequency.viewer import digest, fetch, validate_batch, verify


class Local:
    def __init__(self, *, day=1, mixed=False):
        self.day = day
        self.mixed = mixed
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        params = parse_qs(urlsplit(url).query)
        labels = params["content"][0].split(",")
        cached = self.mixed and len(self.urls) == 1
        raw = json.dumps([
            dict(ngram=label, type="NGRAM", timeseries=[(i+1)/100, 0 if self.mixed and label == labels[-1] else (i+2)/100])
            for i, label in enumerate(labels)
        ]).encode()
        return raw, dict(url=url, sha256=digest(raw), utc=f"2026-01-{self.day+int(cached):02}T00:00:00Z",
                         cached=cached, attempts=0 if cached else 1)


@pytest.mark.parametrize("corpus,old,new", [
    ("fr", ["cle\u0301", "l’amour"], ["clé", "l’amour"]),
    ("iw", ["סֵפֶר", "ספר"], ["סֵפֶר", "ספר"]),
])
def test_profiled_archival_pair_uses_unique_exact_label(tmp_path, corpus, old, new):
    before, after = (tmp_path / name for name in ("before", "after"))
    for path, terms, day in ((before, old, 1), (after, new, 2)):
        fetch(path, terms=terms, corpus=corpus, profile=language_profile(corpus),
              start_year=2007, end_year=2008, transport=Local(day=day))
    result = compare_editions(before, after, terms=old, split_year=2008)
    assert result["terms"] == old
    assert result["years"][0]["cells"][old[0]]["before"] == "0.01"
    assert result["years"][0]["cells"][old[0]]["after"] == "0.01"
    assert f"{old[0]}/{old[1]}" in read_pairs(after, [old], 2007, 2008)[1]
    with pytest.raises(ValueError, match="literal"):
        compare_editions(before, after, terms=["not-word", old[1]], split_year=2008)


def test_identical_request_ledgers_are_replay_only(tmp_path):
    before, after = (tmp_path / name for name in ("before", "after"))
    for path, terms in ((before, ["cle\u0301", "clef"]), (after, ["clé", "clef"])):
        fetch(path, terms=terms, corpus="fr", profile=language_profile("fr"),
              start_year=2007, end_year=2008, transport=Local())
    result = compare_editions(before, after, terms=["clé", "clef"], split_year=2008)
    assert result["scope"] == "replay_only" and result["identical_requests_ledger"]
    assert result["budget"] is None and not result["usable_for_stress_test"]
    assert result["calibration"]["within_budget"] is None


def test_control_normalization_and_verified_acquisition(tmp_path):
    folder = tmp_path / "archive"
    wire = Local()
    fetch(folder, terms=["clef"], corpus="fr", profile=language_profile("fr"),
          start_year=2007, end_year=2008, control="cle\u0301", transport=wire)
    assert parse_qs(urlsplit(wire.urls[0]).query)["content"] == ["clef,clé"]
    assert json.loads((folder/"manifest.json").read_text(encoding="utf8"))["config"]["control"] == "cle\u0301"
    bad = Local()
    with pytest.raises(ValueError, match="positive control"):
        fetch(tmp_path/"bad", terms=["clef"], corpus="fr", profile=language_profile("fr"),
              start_year=2007, end_year=2008, control="le monde", transport=bad)
    assert not bad.urls


def test_mixed_sources_and_control_zero_are_diagnostics(tmp_path):
    folder = tmp_path / "archive"
    fetch(folder, terms=["clef", "clé"], corpus="fr", profile=language_profile("fr"),
          start_year=2007, end_year=2008, batch_size=1, transport=Local(mixed=True))
    counts = verify(folder)
    assert counts["rows"] == 4
    info = counts.acquisition
    assert info["mixed_cache"] and info["cached_batches"] == info["fresh_batches"] == 1
    assert info["utc_start"] == "2026-01-01T00:00:00+00:00"
    assert info["utc_end"] == "2026-01-02T00:00:00+00:00"
    assert info["zero_control_years"] == [2008]


@pytest.mark.parametrize("corpus,tag,terms", [
    ("zh", "chi_sim", ["电脑", "计算机"]), ("fr", "fre", ["clé", "clef"]),
    ("de", "ger", ["Straße", "Strasse"]), ("es", "spa", ["solo", "sólo"]),
    ("it", "ita", ["computer", "calcolatore"]), ("ru", "rus", ["компьютер", "ЭВМ"]),
    ("iw", "heb", ["טלוויזיה", "טלויזיה"]),
])
@pytest.mark.parametrize("edition,end", [(2012, 2008), (2019, 2019)])
def test_verified_historical_routes(tmp_path, corpus, tag, terms, edition, end):
    code = f"{corpus}-{edition}"
    wire = Local()
    profile = language_profile(code)
    dest = tmp_path / "historical"
    fetch(dest, terms=terms, corpus=code, profile=profile,
          start_year=end-1, end_year=end, transport=wire)
    params = parse_qs(urlsplit(wire.urls[0]).query)
    assert params["corpus"] == [corpus]
    assert params["content"] == [",".join(f"{term}:{tag}_{edition}" for term in [*terms, profile.control])]
    assert verify(dest)["rows"] == 4
    with pytest.raises(ValueError, match="coverage"):
        fetch(tmp_path/"outside", terms=terms, corpus=code, profile=profile,
              start_year=end, end_year=end+1, transport=wire)
    assert len(wire.urls) == 1


def test_profiled_family_aliases_rejected_before_request(tmp_path):
    wire = Local()
    with pytest.raises(ValueError, match="same Viewer label"):
        fetch(tmp_path/"overlap", terms=["filmmaker"], families=["film+maker"],
              profile=language_profile("en"), start_year=2007, end_year=2008, transport=wire)
    assert not wire.urls


def test_legacy_float_underflow_does_not_report_returned_control_zero():
    raw = b'[{"ngram":"the","type":"NGRAM","timeseries":[0.08,1e-500,0]}]'
    zeros = set()
    values = validate_batch(raw, ["the"], 2006, 2008, "the", None, exact=False, control_zeros=zeros)
    assert values["the"] == [0.08, 0.0, 0]
    assert zeros == {2008}


def test_profiled_labels_never_fuzzy_match_or_duplicate(tmp_path):
    archive = tmp_path / "fr"
    fetch(archive, terms=["clé", "clef"], corpus="fr", profile=language_profile("fr"),
          start_year=2007, end_year=2008, transport=Local())
    for pair in [("cle", "clef"), ("CLÉ", "clef")]:
        with pytest.raises(ValueError, match="declared"):
            read_pairs(archive, [pair], 2007, 2008)
    with pytest.raises(ValueError, match="distinct"):
        read_pairs(archive, [("clé", "cle\u0301")], 2007, 2008)
    with pytest.raises(ValueError, match="distinct"):
        read_pairs(archive, [("clé", "clef"), ("clef", "cle\u0301")], 2007, 2008)


def test_historical_marked_literals_and_control_keep_exact_label(tmp_path):
    class Altered(Local):
        def get(self, url):
            raw, entry = super().get(url)
            data = json.loads(raw)
            data[0]["ngram"] = "ספר:heb_2019"
            raw = json.dumps(data).encode()
            return raw, dict(entry, sha256=digest(raw))

    kwargs = dict(terms=["סֵפֶר"], control="שָׁל", corpus="iw-2019",
                  profile=language_profile("iw-2019"), start_year=2018, end_year=2019)
    control = Local()
    fetch(tmp_path/"good", transport=control, **kwargs)
    content = parse_qs(urlsplit(control.urls[0]).query)["content"]
    assert content == ["סֵפֶר:heb_2019,שָׁל:heb_2019"]
    assert verify(tmp_path/"good")["rows"] == 2
    with pytest.raises(ValueError, match="unmapped Viewer label"):
        fetch(tmp_path/"altered", transport=Altered(), **kwargs)
    with pytest.raises(ValueError, match="literal single words"):
        fetch(tmp_path/"phrase", transport=Local(), **dict(kwargs, terms=["שלום עולם"]))


def test_same_source_cache_replay_is_not_a_new_capture(tmp_path):
    class Cached(Local):
        def get(self, url):
            raw, entry = super().get(url)
            return raw, dict(entry, cached=True, attempts=0)

    before, after, independent = (tmp_path/name for name in ("before", "after", "independent"))
    params = dict(terms=["clé", "clef"], corpus="fr", profile=language_profile("fr"),
                  start_year=2007, end_year=2008)
    for path, wire in ((before, Local()), (after, Cached()), (independent, Local(day=2))):
        fetch(path, transport=wire, **params)
    report = compare_editions(before, after, terms=params["terms"], split_year=2008)
    assert not report["identical_requests_ledger"] and report["same_source_requests"]
    assert report["scope"] == "replay_only" and report["budget"] is None
    distinct = compare_editions(before, independent, terms=params["terms"], split_year=2008)
    assert distinct["scope"] == "repeat" and distinct["usable_for_stress_test"]


@pytest.mark.parametrize("reused,scope", [
    (("clé", "clef"), "replay_only"),
    (("clé",), "selected_response_overlap"),
    ((), "repeat"),
])
def test_calibration_checks_selected_responses_across_different_ledgers(tmp_path, reused, scope):
    class Mixed(Local):
        def get(self, url):
            target = parse_qs(urlsplit(url).query)["content"][0].split(",")[0]
            if target in (*reused, "autre"):
                raw, entry = Local().get(url)
                return raw, dict(entry, cached=True, attempts=0, utc="2026-01-01T01:00:00+01:00")
            return super().get(url)

    before, after = tmp_path / "before", tmp_path / "after"
    params = dict(corpus="fr", profile=language_profile("fr"), batch_size=1, start_year=2007, end_year=2008)
    fetch(before, terms=["clé", "clef", "autre"], control="là", transport=Local(), **params)
    fetch(after, terms=["cle\u0301", "clef", "autre", "different"], control="la\u0300", transport=Mixed(day=2), **params)
    report = compare_editions(before, after, terms=["clé", "clef"], split_year=2008)

    assert not report["identical_requests_ledger"] and not report["same_source_requests"]
    assert report["scope"] == scope
    assert report["selected_response_lineage"]["shared_terms"] == list(reused)
    assert report["selected_response_lineage"]["unknown_terms"] == []
    assert len(report["years"]) == 2 and report["calibration"]["positive_cells"] == 2
    assert report["budget"] == (None if reused else "0")
    assert report["holdout"]["within_budget"] == (None if reused else 2)
    assert report["usable_for_stress_test"] == (not reused)


def test_unknown_selected_response_lineage_withholds_calibration(tmp_path, monkeypatch):
    before, after = tmp_path / "before", tmp_path / "after"
    terms = ["clé", "clef"]
    for path, day in ((before, 1), (after, 2)):
        fetch(path, terms=terms, corpus="fr", profile=language_profile("fr"),
              start_year=2007, end_year=2008, transport=Local(day=day))
    verify_snapshot = revisions._verify

    def without_selected_label(path):
        snapshot = verify_snapshot(path)
        if path == after:
            del snapshot.acquisition["response_sources_by_label"]["clef"]
        return snapshot

    monkeypatch.setattr(revisions, "_verify", without_selected_label)
    report = compare_editions(before, after, terms=terms, split_year=2008)

    assert report["scope"] == "selected_response_unknown"
    assert report["selected_response_lineage"] == dict(shared_terms=[], unknown_terms=["clef"])
    assert report["budget"] is None and report["holdout"]["within_budget"] is None
    assert not report["usable_for_stress_test"] and len(report["years"]) == 2


def test_each_batch_validator_keeps_its_own_labels(tmp_path):
    from usage_frequency.transport import Transport

    callbacks = []

    class Recorder(Transport):
        def get(self, url, *, validate=None):
            blob, meta = Local().get(url)
            validate(blob)
            callbacks.append((validate, blob))
            return blob, meta

    fetch(tmp_path / "archive", terms=["clé", "clef"], corpus="fr", profile=language_profile("fr"),
          start_year=2007, end_year=2008, batch_size=1, transport=Recorder(tmp_path / "cache"))
    assert len(callbacks) == 2
    for validate, blob in callbacks:
        validate(blob)


def test_date_support_uses_distinct_editions_and_preserves_censoring(tmp_path, capsys):
    from ngram_dynamics.audit import main

    editions = ["fr-2012", "fr-2019"]
    for name in editions:
        fetch(tmp_path / name, terms=["clé", "clef"], corpus=name, profile=language_profile(name),
              start_year=2007, end_year=2008, transport=Local())
    archives = [str(tmp_path / name) for name in editions]
    flags = ["--terms", "clé", "clef", "--start-year", "2007", "--endpoint", "2008"]
    assert main(["date-support", *archives, *flags]) == 0
    report = json.loads(capsys.readouterr().out)
    assert [a["corpus"] for a in report["archives"]] == editions
    leading = report["directions"]["clef"]
    assert leading["across_editions"]["common_confirmed_suffix"] == [2007, 2008]
    assert leading["across_editions"]["resolved_hull"] is None
    assert leading["contrasts"][0]["classification"] == "indeterminate"
    assert report["directions"]["clé"]["across_editions"]["common_confirmed_suffix"] is None
    with pytest.raises(SystemExit) as exc:
        main(["date-support", archives[0], archives[0], *flags])
    assert exc.value.code == 2
    assert "distinct edition labels" in capsys.readouterr().err


def test_shift_has_a_witness_only_when_both_editions_resolve_the_onset():
    from temporal_rank import terminal_support

    versions = {"first": {2000: "clef", 2001: "clé", 2002: "clé"},
                "second": {2000: "clef", 2001: "clef", 2002: "clé"}}
    options = dict(start_year=2000, end_year=2002, terms=["clé", "clef"], leader="clé")
    report = terminal_support(versions, **options)
    contrast, = report["contrasts"]
    assert contrast["witness_year"] == 2001
    assert contrast["onset_shift"] == 1 and contrast["classification"] == "shifted"
    del versions["second"][2001]
    report = terminal_support(versions, **options)
    contrast, = report["contrasts"]
    assert contrast["witness_year"] is None and contrast["onset_shift"] is None
    assert contrast["unresolved_years"] == [2001] and contrast["classification"] == "indeterminate"
    assert report["across_editions"]["resolved_hull"] is None


@pytest.mark.parametrize("term,family", [("Kx", "\u212a+x"), ("가", "\u1100+\u1161")])
def test_new_profiled_families_check_normalization_after_joining(term, family, tmp_path):
    from usage_frequency.viewer import queries

    config = dict(terms=[term], families=[family], profile=language_profile("en"))
    wire = Local()
    with pytest.raises(ValueError, match="NFC"):
        fetch(tmp_path / "archive", **config, transport=wire, start_year=2007, end_year=2008)
    assert wire.urls == []
    old = queries(**config, _replay=True)
    assert len(old) == 5 and old[1].label == family.replace("+", "")
    assert queries(terms=[term], families=[family], profile=language_profile("en", normalization="none")) == old
    assert len(queries(terms=["colour"], families=["film+maker"], profile=config["profile"])) == 5
