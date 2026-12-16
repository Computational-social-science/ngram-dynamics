import csv
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from usage_frequency import fetch, queries, verify, decode


class MockViewer:
    def __init__(self, change=False):
        self.calls = 0
        self.change = change

    def get(self, url):
        self.calls += 1
        query = parse_qs(urlsplit(url).query)
        assert query["smoothing"] == ["0"]
        count = int(query["year_end"][0]) - int(query["year_start"][0]) + 1
        rows = []
        for word in reversed(query["content"][0].split(",")):
            if word.startswith("[") and " - " not in word:
                continue
            seq = [0.0] * count
            seq[-1] = 0.02 + 0.01 * (self.change and self.calls > 1)
            rows.append(dict(ngram=word.strip("[]"), type="NGRAM", parent="", timeseries=seq))
        raw = json.dumps(rows).encode()
        return raw, {"sha256": hashlib.sha256(raw).hexdigest(), "url": url, "utc": "2026-12-15T00:00:00Z",
                     "cached": False, "attempts": 1}


def test_operator(tmp_path):
    folder = tmp_path / "results"
    client = MockViewer()
    counts = fetch(folder, terms=["filmmaker"], families=["film+maker"], transport=client)
    assert counts == verify(folder) == dict(years=223, channels=5, returned=4, unavailable=1, rows=1115)
    with (folder / "annual.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["status"] == "returned_zero" and rows[-1]["status"] == "unavailable"
    assert rows[-1]["fraction"] == "" and rows[222]["year"] == "2022"
    assert float(rows[222]["per_billion"]) == 2e7 and client.calls == 1
    with pytest.raises(FileExistsError):
        fetch(folder, terms=["cat"], transport=client)
    assert client.calls == 1
    (folder / "annual.csv").write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        verify(folder)


@pytest.mark.parametrize("options", [
    {"terms":["x+z"]}, {"families":["cat"]}, {"terms":["cat","cat"]},
    {"families":["a+b+c"]}, {"terms":["the_NOUN"]}, {"terms":["*"]},
    {"terms":["cat"],"corpus":"eng_2019"}, {"terms":["x"],"start_year":2023},
    {"terms":["x"],"corpus":"fr"}, {"terms":["x"],"batch_size":0}])
def test_reject_before_query(tmp_path, options):
    client = MockViewer()
    with pytest.raises(ValueError):
        fetch(tmp_path/"r",transport=client,**options)
    assert not client.calls


def test_control_drift(tmp_path):
    with pytest.raises(ValueError,match="Control changed"):
        fetch(tmp_path/"r",terms=["a","b"],transport=MockViewer(True),batch_size=1)
    assert not (tmp_path/"r").exists()


def test_foreign_and_truncated():
    row = dict(type="NGRAM",ngram="x",timeseries=[0]*223)
    for batch in [[row,row],[dict(row,timeseries=[0]*222)],[dict(row,ngram="y")],
                  [dict(row,timeseries=[float("nan")]*223)]]:
        with pytest.raises(ValueError):
            decode(json.dumps(batch), ["x"])
    assert queries(families=["ice+cream"])[1].label == "ice - cream"

def test_spaced_literal_hyphens_are_distinct_queries():
    q = queries(families=["over+correction"])
    assert (q[1].expression, q[1].label) == ("[over - correction]", "over - correction")
    assert (q[3].expression, q[3].label) == ("[over-correction]", "over-correction")
    assert queries(terms=["over-correction"])[0].expression == q[1].expression

def test_explicit_input_roundtrip(tmp_path):
    explicit = "[over - correction]"
    q = queries(terms=[explicit])[0]
    assert (q.expression, q.label) == (explicit, "over - correction")
    counts = fetch(tmp_path/"run", terms=[explicit], transport=MockViewer())
    assert counts["returned"] == 1 and counts == verify(tmp_path/"run")
    log = json.loads((tmp_path/"run"/"requests.jsonl").read_bytes())
    assert parse_qs(urlsplit(log["url"]).query)["content"] == [explicit+",the"]
    for invalid in ["[over-correction]", "over - correction", "[over -correction]", "[over- correction]"]:
        with pytest.raises(ValueError):
            queries(terms=[invalid])
