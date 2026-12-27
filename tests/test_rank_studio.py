"""Offline request, response and loopback controls for Rank Studio."""

import hashlib
import http.client
import json
import runpy
import threading
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest


@pytest.fixture
def studio():
    script = Path(__file__).resolve().parents[1] / "scripts" / "rank_studio.py"
    return runpy.run_path(str(script))


class ViewerFixture:
    def __init__(self, *, drifting=False):
        self.requests = []
        self.drifting = drifting

    def get(self, url):
        self.requests.append(url)
        parts = urlsplit(url)
        assert (parts.scheme, parts.netloc, parts.path) == ("https", "books.google.com", "/ngrams/json")
        query = parse_qs(parts.query)
        assert query["smoothing"] == ["0"]
        labels = query["content"][0].split(",")
        assert labels[-1] == "the"
        assert labels.count("the") == 1
        length = int(query["year_end"][0]) - int(query["year_start"][0]) + 1
        values = {"zero": "0", "precise": "0.10000000000000000001",
                  "the": "0.8" if not self.drifting or len(self.requests) == 1 else "0.7"}
        result = ",".join('{"type":"NGRAM","ngram":' + json.dumps(key) + ',"timeseries":[' +
                          ",".join([values.get(key, "0.2")] * length) + "]}"
                          for key in reversed(labels) if key != "missing")
        raw = ("[" + result + "]").encode()
        return raw, {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}


def payload(terms=None):
    return dict(corpus="en", terms=["the", "zero", "missing", "precise"] if terms is None else terms,
                start=2000, end=2001)


def test_twenty_terms_exact_order_zero_missing_and_positive_control(studio):
    terms = ["the", "zero", "missing", "precise", "Term"] + [f"term{i}" for i in range(15)]
    viewer = ViewerFixture()
    result = studio["retrieve"](payload(terms), viewer)
    assert result["terms"] == terms and result["corpus"] == "en"
    assert [row[:6] for row in result["rows"]] == [
        [2000, "0.8", "0", None, "0.10000000000000000001", "0.2"],
        [2001, "0.8", "0", None, "0.10000000000000000001", "0.2"],
    ]
    assert len(viewer.requests) == 3
    assert [record["url"] for record in result["sources"]] == viewer.requests
    with pytest.raises(ValueError, match="Control changed"):
        studio["retrieve"](payload(terms), ViewerFixture(drifting=True))


@pytest.mark.parametrize("bad", [
    dict(terms=["a", "b", "c"]),
    dict(terms=["a", "b", "c", "a"]),
    dict(terms=["a", "b", "c", "https://example.test"]),
    dict(terms=["a", "b", "c", "[a - b]"]),
    dict(start=True),
    dict(start=1800, end=2023),
    dict(corpus=["en"]),
    dict(corpus="en-US"),
    dict(url="https://example.test"),
])
def test_invalid_input_never_contacts_viewer(studio, bad):
    viewer = ViewerFixture()
    with pytest.raises(studio["InputError"]):
        studio["retrieve"](payload() | bad, viewer)
    assert viewer.requests == []


def test_loopback_routes_require_origin_and_token_and_recover(studio, tmp_path):
    folder = tmp_path / "docs" / "i18n"
    folder.mkdir(parents=True)
    (folder / "studio.html").write_text("<title>Studio fixture</title>", encoding="utf8")
    (folder / "unrelated.html").write_text("not served", encoding="utf8")
    viewer = ViewerFixture()
    with studio["StudioServer"](root=tmp_path, client=viewer) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def query(method, path, headers=None, body=None):
            with closing(http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)) as client:
                client.request(method, path, body=body, headers=headers or {})
                response = client.getresponse()
                assert response.getheader("Access-Control-Allow-Origin") is None
                return response.status, response.read(), response.headers

        try:
            assert query("GET", "/studio.html?ui=zh-CN")[2]["Location"] == "/docs/i18n/studio.html?ui=zh-CN"
            assert query("GET", "/docs/i18n/studio.html")[0] == 200
            for target in ("/docs/i18n/unrelated.html", "/docs/i18n/", "/docs/i18n/../i18n/studio.html"):
                assert query("GET", target)[0] == 404
            assert query("GET", "/docs/i18n/studio.html", {"Host": "example.test"})[0] == 403
            assert query("GET", "/api/capabilities")[0] == 403
            assert query("GET", "/api/capabilities", {"Origin": "https://example.test"})[0] == 403
            status, raw, _ = query("GET", "/api/capabilities", {"Sec-Fetch-Site": "same-origin"})
            assert status == 200
            token = json.loads(raw)["token"]
            headers = {"Origin": server.origin, "Content-Type": "application/json", "X-Ngram-Token": token}
            valid = json.dumps(payload())
            assert query("POST", "/api/ranks", headers | {"Origin": "null"}, valid)[0] == 403
            assert query("POST", "/api/ranks", headers | {"X-Ngram-Token": "wrong"}, valid)[0] == 403
            assert query("POST", "/api/ranks", headers | {"Content-Type": "text/plain"}, valid)[0] == 415
            for invalid in ("null", "[]", "{", '{"corpus":"en","corpus":"en"}'):
                assert query("POST", "/api/ranks", headers, invalid)[0] == 400
            assert query("POST", "/api/ranks", headers, " " * 16_385)[0] == 413
            oversized = " " * 49_152
            assert query("POST", "/api/ranks", headers, oversized)[0] == 413
            assert query("POST", "/api/ranks", headers | {"Origin": "null"}, oversized)[0] == 403
            assert query("POST", "/api/ranks", headers | {"Content-Type": "text/plain"}, oversized)[0] == 415
            # The server must answer even if a client announces a body and sends none.
            with closing(http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=1)) as client:
                client.request("POST", "/api/ranks", headers=headers | {"Content-Length": "16385"})
                response = client.getresponse()
                assert response.status == 413
                assert json.loads(response.read())["error"]
            assert viewer.requests == []
            status, raw, _ = query("POST", "/api/ranks", headers, valid)
            assert status == 200
            assert json.loads(raw)["rows"][0] == [2000, "0.8", "0", None, "0.10000000000000000001"]
            assert len(viewer.requests) == 1
        finally:
            server.shutdown()
            thread.join(timeout=5)



def test_transport_caps_a_response_and_keeps_shared_429_cooldown(studio, monkeypatch):
    from email.message import Message
    from io import BytesIO
    from urllib.error import HTTPError

    class MemoryResponse(BytesIO):
        status = 200
        headers = Message()

    monkeypatch.setitem(studio["BoundedResponse"].read.__globals__, "MAX_UPSTREAM", 8)
    with pytest.raises(studio["TransportError"], match="too large"):
        studio["BoundedResponse"](MemoryResponse(b"x" * 9)).read()

    class Busy:
        count = 0

        def open(self, url, *, timeout):
            self.count += 1
            headers = Message()
            headers["Retry-After"] = "10"
            raise HTTPError(url, 429, "Busy", headers, None)

    client = studio["StudioTransport"]()
    opener = Busy()
    client._opener = opener
    url = "https://books.google.com/ngrams/json?corpus=en"
    for _ in range(2):
        with pytest.raises(studio["RateLimited"]):
            client.get(url)
    assert opener.count == 1


def test_nfc_collision_fails_before_viewer(studio):
    client = ViewerFixture()
    with pytest.raises(studio["InputError"]):
        studio["retrieve"]({"corpus": "fr", "terms": ["é", "e\u0301", "b", "c"],
                            "start": 2000, "end": 2001}, client)
    assert client.requests == []


@pytest.mark.parametrize(("corpus", "control", "terms", "expected"), [
    ("iw", "של", ["בית־ספר", "בית ספר", "בית-ספר", "בית - ספר"],
     ["בית־ספר", "בית ספר", "[בית-ספר]", "[בית - ספר]"]),
    ("en", "the", ["x y", "x-y", "x - y", "xy"], ["x y", "[x-y]", "[x - y]", "xy"]),
])
def test_literal_query_forms_have_distinct_labels(studio, corpus, control, terms, expected):
    selected, requested, batches = studio["query_batches"](corpus, terms, 2000, 2001)
    assert selected == control
    assert [(q.key, q.expression, q.label) for q in requested] == list(zip(terms, expected, terms, strict=True))
    assert len(batches) == 1
    url, labels = batches[0]
    assert parse_qs(urlsplit(url).query)["content"] == [",".join([*expected, control])]
    assert labels == [*terms, control]

    class LiteralReply:
        def get(self, captured_url):
            assert captured_url == url
            result = [{"type": "NGRAM", "ngram": key, "timeseries": [i/10, i/10]}
                      for i, key in enumerate(labels, 1)]
            raw = json.dumps(result[::-1]).encode()
            return raw, {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}

    result = studio["retrieve"](payload(terms) | {"corpus": corpus}, LiteralReply())
    assert result["terms"] == terms
    assert result["rows"] == [[y, "0.1", "0.2", "0.3", "0.4"] for y in (2000, 2001)]


@pytest.mark.parametrize("bad", ["a  b", "a -b", "a- b", "a  - b", "a -  b", "a -- b",
                                 "a\tb", "a־b", "a−b", "a‐b", "a--b", "a+", "[a-b]", " a-b"])
def test_literal_spacing_and_hyphen_validation(studio, bad):
    client = ViewerFixture()
    with pytest.raises(studio["InputError"]):
        studio["retrieve"](payload(["a", "b", "c", bad]), client)
    assert client.requests == []


def test_one_literal_query_rejects_provider_hyphen_substitution(studio):
    client = ViewerFixture()

    class ChangedLabel:
        def get(self, url):
            raw, _ = client.get(url)
            data = json.loads(raw)
            next(r for r in data if r["ngram"] == "[x-y]")["ngram"] = "x - y"
            blob = json.dumps(data).encode()
            return blob, dict(url=url, sha256=hashlib.sha256(blob).hexdigest())

    with pytest.raises(ValueError, match="unmapped Viewer label"):
        studio["retrieve"](payload(["x-y", "word", "other", "form"]), ChangedLabel())
    assert len(client.requests) == 1


def test_existing_query_defaults_keep_tokenized_hyphens(studio):
    from usage_frequency.profiles import language_profile
    from usage_frequency.viewer import queries

    profile = language_profile("en")
    old = queries(terms=["x-y", "x y", "[p - q]"], profile=profile)
    assert [(q.expression, q.label) for q in old] == [
        ("[x - y]", "x - y"), ("x y", "x y"), ("[p - q]", "p - q")]
    with pytest.raises(ValueError):
        queries(terms=["x - y"], profile=profile)
