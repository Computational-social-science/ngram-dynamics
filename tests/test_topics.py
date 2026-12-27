"""Controls for the public topic projection and its frozen source register."""

from copy import deepcopy
import json
from urllib.parse import urlencode

import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_topics as topics


def panel(spec):
    query = urlencode(dict(content=",".join(spec["request"]), corpus=spec["corpus"],
                           year_start=topics.FIRST, year_end=topics.LAST, smoothing=0))
    evidence = dict(url="https://books.google.com/ngrams/json?" + query,
                    sha256="a"*64, manifest_sha256="b"*64, annual_sha256="c"*64,
                    retrieved_utc="2026-12-27T00:00:00Z",
                    control=spec["control"], request_control=spec["control"])
    return dict(topics.identity(spec), source=evidence,
                rows=[[y, "0", None, "1.00000e-20", "0.125"]
                      for y in range(topics.FIRST, topics.LAST + 1)])


def test_preserves_roster_order_and_missing_values():
    specs = topics.read_ledger(topics.LEDGER)
    assert len(specs) == 40
    literal = "\u05d1\u05d9\u05ea\u05be\u05e1\u05e4\u05e8"
    spec = next(s for s in specs if literal in s["terms"])
    item = panel(spec)
    topics.validate_panel(item, spec)
    data = {"series": [item]}
    text = topics.render_csv(data).decode("utf8")
    assert f"iw/society,1970,{literal}," in text
    row = item["rows"][0]
    for term, value in zip(item["terms"], row[1:], strict=True):
        original = "" if value is None else value
        assert f"iw/society,1970,{term},{original}\n" in text


def test_wrong_corpus_calendar_and_literal_are_rejected():
    spec = topics.read_ledger(topics.LEDGER)[0]
    original = panel(spec)
    for key, value in [("corpus", "en-US"), ("year_end", "2021"), ("content", "red,blue,green,Yellow,the")]:
        candidate = deepcopy(original)
        scheme = urlsplit(candidate["source"]["url"])
        query = dict(parse_qsl(scheme.query)) | {key: value}
        candidate["source"]["url"] = scheme._replace(query=urlencode(query)).geturl()
        with pytest.raises(ValueError):
            topics.validate_panel(candidate, spec)
    shifted = deepcopy(original)
    shifted["rows"] = shifted["rows"][1:]
    with pytest.raises(ValueError, match="Incomplete annual"):
        topics.validate_panel(shifted, spec)


def test_ledger_tampering_is_rejected(tmp_path):
    path = tmp_path / "ledger.csv"
    path.write_bytes(topics.LEDGER.read_bytes().replace(b"red,blue", b"red,cyan"))
    with pytest.raises(ValueError, match="digest mismatch"):
        topics.read_ledger(path)

def test_known_unrequested_form_is_recorded_and_never_merged():
    spec = next(s for s in topics.read_ledger(topics.LEDGER) if s["theme"] == "colors" and s["corpus"] == "ru")
    alternate = "\u0437\u0435\u043b\u0435\u043d\u044b\u0439"
    request_label = "\u0437\u0435\u043b\u0451\u043d\u044b\u0439"
    n = topics.LAST - topics.FIRST + 1
    raw = [{"ngram": t, "type": "NGRAM", "timeseries": [0.01] * n}
           for t in [t for t in spec["request"] if t != request_label] + [alternate]]
    rows, excluded = topics.literal_values(json.dumps(raw).encode(), spec)
    assert excluded == [alternate]
    assert all(row[spec["terms"].index(request_label) + 1] is None for row in rows)
    raw[-1]["ngram"] += "?"
    with pytest.raises(ValueError, match="unmapped Viewer label"):
        topics.literal_values(json.dumps(raw).encode(), spec)

def test_literal_archive_replays_and_detects_tampering(tmp_path):
    spec = next(s for s in topics.read_ledger(topics.LEDGER) if s["theme"] == "politics" and s["corpus"] == "zh")
    response = [{"ngram": label, "type": "NGRAM", "timeseries": [1e-8] * (topics.LAST - topics.FIRST + 1)}
                for label in [*spec["terms"][:3], spec["control"], "\u72ec\u88c1 \u5236"]]
    blob = json.dumps(response).encode("utf8")

    class Captured:
        def get(self, url, *, validate):
            assert url == topics.literal_url(spec)
            validate(blob)
            return blob, dict(url=url, sha256=topics.sha(blob), utc="2026-12-27T00:00:00Z",
                              cached=False, attempts=1)

    folder = tmp_path / "unused"
    topics.literal_capture(folder, spec, Captured())
    rows, evidence = topics.panel_archive(folder, spec)
    assert rows[0][-1] is None
    assert evidence["excluded_response_labels"] == ["\u72ec\u88c1 \u5236"]
    (folder / "response.json").write_bytes(blob + b"\n")
    with pytest.raises(ValueError, match="Literal response digest mismatch"):
        topics.panel_archive(folder, spec)


def test_review_notes_are_optional_and_do_not_change_the_queries(tmp_path):
    expected = topics.read_ledger(topics.LEDGER)
    raw = topics.LEDGER.read_bytes()
    path = tmp_path / "rosters.csv"
    path.write_bytes(raw.replace(b"pending", b""))
    assert topics.read_ledger(path) == expected
    path.write_bytes(b"\n".join(b",".join(row.split(b",")[:7]) for row in raw.splitlines()) + b"\n")
    assert topics.read_ledger(path) == expected
