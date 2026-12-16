"""Transport fixtures exercise retries and cache integrity without network access."""

import unittest
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from usage_frequency import transport


URL = "https://books.google.com/ngrams/json?content=ice+cream"
OTHER_URL = "https://books.google.com/ngrams/json?content=tea+cup"
BODY = b'[{"ngram":"ice cream"}]'


class Response:
    def __init__(self, body=BODY, status=200):
        self.body = body
        self.status = status
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self):
        return self.body


class Clock:
    def __init__(self):
        self.instant = 100
        self.sleeps = []

    def monotonic(self):
        return self.instant

    def sleep(self, delay):
        self.sleeps.append(delay)
        self.instant += delay


class TransportTests(unittest.TestCase):
    def setUp(self):
        local = TemporaryDirectory()
        self.addCleanup(local.cleanup)
        self.cache = Path(local.name)
        self.clock = Clock()
        for key in ("monotonic", "sleep"):
            p = patch.object(transport.time, key, getattr(self.clock, key))
            p.start()
            self.addCleanup(p.stop)

    def test_verified_offline_cache_and_content_addressing(self):
        client = transport.Transport(self.cache)
        with patch.object(client._opener, "open", side_effect=[Response(), Response()]) as opened:
            first, meta = client.get(URL)
            client.get(OTHER_URL)
            opened.assert_any_call(URL, timeout=25)
        self.assertEqual(first, BODY)
        self.assertEqual(meta["attempts"], 1)
        self.assertFalse(meta["cached"])
        self.assertEqual(len(list((self.cache / "objects").iterdir())), 1)
        self.assertEqual(len(list((self.cache / "urls").iterdir())), 2)
        self.assertAlmostEqual(self.clock.sleeps[0], 2.1)
        offline = transport.Transport(self.cache, offline=True)
        with patch.object(offline._opener, "open") as opened:
            replay, hit = offline.get(URL)
            with self.assertRaises(transport.OfflineMiss):
                offline.get(URL + "x")
            opened.assert_not_called()
        self.assertEqual(first, replay)
        self.assertEqual(hit, dict(meta, cached=True, attempts=0))

    def test_corruption_and_refresh_fail_closed(self):
        client = transport.Transport(self.cache)
        with patch.object(client._opener, "open", return_value=Response()):
            _, original = client.get(URL)
        (self.cache / "objects" / f"{original['sha256']}.json").write_bytes(b"[]")
        refresh = transport.Transport(self.cache, refresh=True)
        with patch.object(refresh._opener, "open") as opened:
            with self.assertRaises(transport.CacheCorruption):
                refresh.get(URL)
            opened.assert_not_called()

    def test_refresh_replaces_index_only_after_valid_response(self):
        client = transport.Transport(self.cache)
        with patch.object(client._opener, "open", return_value=Response()):
            _, initial = client.get(URL)
        refresh = transport.Transport(self.cache, refresh=True)
        with patch.object(refresh._opener, "open", return_value=Response(b"{}")):
            with self.assertRaises(transport.TransportError):
                refresh.get(URL)
        self.assertEqual(client.get(URL)[1]["sha256"], initial["sha256"])
        with patch.object(refresh._opener, "open", return_value=Response(b"[]")):
            _, updated = refresh.get(URL)
        self.assertNotEqual(updated["sha256"], initial["sha256"])
        self.assertEqual(client.get(URL)[0], b"[]")
        self.assertEqual(len(list((self.cache / "objects").iterdir())), 2)

    def test_application_validation_does_not_replace_a_good_cache_entry(self):
        client = transport.Transport(self.cache)
        with patch.object(client._opener, "open", return_value=Response()):
            _, initial = client.get(URL)
        refresh = transport.Transport(self.cache, refresh=True)

        def validate(raw):
            if raw != BODY:
                raise ValueError("Wrong series label")

        with patch.object(refresh._opener, "open", return_value=Response(b"[]")):
            with self.assertRaisesRegex(ValueError, "Wrong series label"):
                refresh.get(URL, validate=validate)
        offline = transport.Transport(self.cache, offline=True)
        self.assertEqual(offline.get(URL, validate=validate)[1]["sha256"], initial["sha256"])
        self.assertEqual(len(list((self.cache / "objects").iterdir())), 1)

    def test_retry_after_and_retry_bound(self):
        unavailable = HTTPError(URL, 503, "Busy", {"Retry-After": "8"}, None)
        client = transport.Transport(self.cache)
        with patch.object(client._opener, "open",
                          side_effect=[unavailable, IncompleteRead(b"["), Response()]):
            self.assertEqual(client.get(URL)[1]["attempts"], 3)
        self.assertAlmostEqual(self.clock.sleeps[0], 8)
        self.assertAlmostEqual(self.clock.sleeps[1], 2.1)
        with patch.object(client._opener, "open", side_effect=TimeoutError) as opened:
            with self.assertRaisesRegex(transport.TransportError, "3 attempts"):
                client.get(OTHER_URL)
            self.assertEqual(opened.call_count, 3)

    def test_rate_limit_and_redirect_abort(self):
        client = transport.Transport(self.cache)
        blocked = HTTPError(URL, 429, "Busy", {"Retry-After": "120"}, None)
        with patch.object(client._opener, "open", side_effect=blocked) as opened:
            with self.assertRaises(transport.RateLimited) as error:
                client.get(URL)
            self.assertEqual(error.exception.retry_after, 120)
            with self.assertRaises(transport.RateLimited):
                client.get(OTHER_URL)
            opened.assert_called_once()
        other = transport.Transport(self.cache)
        redirect = HTTPError(URL, 302, "Redirect", {"Location": "https://example.org"}, None)
        with patch.object(other._opener, "open", side_effect=redirect) as opened:
            with self.assertRaisesRegex(transport.TransportError, "302"):
                other.get(URL)
            opened.assert_called_once()
        self.assertIsNone(transport._RejectRedirects().redirect_request(
            None, None, 302, "", {}, "https://example.org"
        ))

    def test_reject_unsupported_urls_and_payloads(self):
        client = transport.Transport(self.cache)
        bad_urls = [
            "http://books.google.com/ngrams/json?x",
            "https://books.google.com.evil.example/ngrams/json?x",
            "https://books.google.com:443/ngrams/json?x",
            "https://books.google.com@elsewhere.example/ngrams/json?x",
            "https://books.google.com/ngrams/json?%",
            URL + "#frag",
            URL + "\n",
            "https://books.google.com/ngrams/graph?x",
        ]
        with patch.object(client._opener, "open") as opened:
            for url in bad_urls:
                with self.subTest(url=url), self.assertRaises(ValueError):
                    client.get(url)
            opened.assert_not_called()
        for body in (b"{}", b"invalid JSON", b"[NaN]", b"\xff"):
            with patch.object(client._opener, "open", return_value=Response(body)):
                with self.subTest(body=body), self.assertRaises(transport.TransportError):
                    client.get(URL)
        self.assertFalse((self.cache / "urls").exists())
