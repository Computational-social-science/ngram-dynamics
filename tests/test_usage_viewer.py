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
                  [dict(row,ngram=["x"])], [dict(row,timeseries=[float("nan")]*223)]]:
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


def test_response_rejects_duplicate_json_fields():
    payload = b'[{"type":"NGRAM","ngram":"wrong","ngram":"x","timeseries":[0]}]'
    with pytest.raises(ValueError, match="Duplicate JSON field"):
        decode(payload, ["x"], 2022, 2022)


def test_forged_ledger_metadata_fails_replay(tmp_path):
    folder = tmp_path / "run"
    fetch(folder, terms=["x"], transport=MockViewer())
    ledger = folder / "requests.jsonl"
    manifest_path = folder / "manifest.json"
    record = json.loads(ledger.read_bytes())
    changed = json.dumps(dict(record, utc="not a timestamp", cached=True, attempts=4)).encode() + b"\n"
    ledger.write_bytes(changed)
    manifest = json.loads(manifest_path.read_bytes())
    manifest["sha256"]["requests.jsonl"] = hashlib.sha256(changed).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf8")
    with pytest.raises(ValueError, match="request metadata"):
        verify(folder)


def test_quote_modes_and_shared_query_keep_distinct_provenance(tmp_path):
    target = tmp_path / "result"
    client = MockViewer()
    fetch(target, terms=["ice-cream", "[ice - cream]", "icecream", "the"],
          families=["ice+cream"], batch_size=1, start_year=2022, transport=client)
    rows = list(csv.DictReader((target / "annual.csv").read_text(encoding="utf8").splitlines()))
    by_channel = {(row["key"], row["channel"]): row for row in rows}
    standard = by_channel["ice+cream", "hyphen"]
    assert by_channel["ice-cream", "term"]["response_sha256"] == standard["response_sha256"]
    assert by_channel["[ice - cream]", "term"]["response_sha256"] == standard["response_sha256"]
    assert by_channel["ice+cream", "bracket"]["status"] == "unavailable"
    assert by_channel["the", "term"]["status"] == "positive"


def test_positive_underflow_is_not_a_returned_zero(tmp_path):
    from decimal import Decimal

    class TinyViewer:
        def get(self, url):
            blob = (b'[{"type":"NGRAM","ngram":"x","timeseries":[1e-400]},'
                    b'{"type":"NGRAM","ngram":"the","timeseries":[0.02]}]')
            return blob, dict(url=url, sha256=hashlib.sha256(blob).hexdigest(),
                              utc="2026-12-15T00:00:00Z", cached=False, attempts=1)

    folder = tmp_path / "run"
    fetch(folder, terms=["x"], start_year=2022, transport=TinyViewer())
    row, = csv.DictReader((folder / "annual.csv").read_text(encoding="utf8").splitlines())
    assert row["status"] == "positive"
    assert Decimal(row["fraction"]) == Decimal("1e-400")
    assert verify(folder)["returned"] == 1


def test_ordinary_legacy_manifest_replays(tmp_path):
    folder = tmp_path / "legacy"
    counts = fetch(folder, families=["ice+cream"], transport=MockViewer())
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    del manifest["config"]["fraction_encoding"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf8")
    with pytest.raises(ValueError, match="encoding"):
        verify(folder)
    # The hashes and binary64 summary below come from the released 0.1.0 wheel.
    manifest["version"] = "1.0.1"
    manifest["sha256"] = {
        "annual.csv": "a93ebae46374ddc85fc6605fbc2d8eb84545d14efa36edcb39f6a726f76803d7",
        "series.csv": "e596021d81cfd529a72d84490cba3306ec5fee69fd6694f2c636ae19ec8592b1",
        "requests.jsonl": "0f567af2f939de75294bd50f57b155ec47cf8e61855452be3a585142ebb312ae",
    }
    summary = folder / "series.csv"
    lines = summary.read_bytes().splitlines()
    for i in (1, 2, 3):
        lines[i] = lines[i].rsplit(b",", 1)[0] + b",8.968609865470852e-05"
    summary.write_bytes(b"\n".join(lines) + b"\n")
    manifest_path.write_text(json.dumps(manifest), encoding="utf8")
    assert verify(folder) == counts


def test_export_preserves_decimal_scale_and_close_mean(tmp_path):
    from decimal import Decimal, localcontext

    class PreciseViewer:
        def get(self, url):
            blob = (b'[{"type":"NGRAM","ngram":"x","timeseries":[0.50000000000000000000001,0.5]},'
                    b'{"type":"NGRAM","ngram":"y","timeseries":[1.3e-12,0]},'
                    b'{"type":"NGRAM","ngram":"the","timeseries":[0.02,0.02]}]')
            return blob, dict(url=url, sha256=hashlib.sha256(blob).hexdigest(),
                              utc="2026-12-15T00:00:00Z", cached=False, attempts=1)

    folder = tmp_path / "decimal"
    with localcontext() as context:
        context.prec = 5
        fetch(folder, terms=["x", "y"], start_year=2021, transport=PreciseViewer())
    verify(folder)
    annual = list(csv.DictReader((folder / "annual.csv").read_text(encoding="utf8").splitlines()))
    assert all(Decimal(row["fraction"]) * 10**9 == Decimal(row["per_billion"]) for row in annual)
    summary = list(csv.DictReader((folder / "series.csv").read_text(encoding="utf8").splitlines()))
    assert Decimal(summary[0]["mean_fraction"]) == Decimal("0.500000000000000000000005")


def test_transport_rejects_application_invalid_response_before_caching(tmp_path):
    from unittest.mock import MagicMock, patch
    from usage_frequency import Transport

    cache = tmp_path / "cache"
    client = Transport(cache, delay=0)
    bad = MagicMock(status=200)
    bad.read.return_value = b'[{"type":"NGRAM","ngram":"x","timeseries":[0]}]'
    context = MagicMock()
    context.__enter__.return_value = bad
    with patch.object(client._opener, "open", return_value=context):
        with pytest.raises(ValueError, match="positive control"):
            fetch(tmp_path / "run", terms=["x"], start_year=2022, transport=client)
    assert not (cache / "urls").exists()
