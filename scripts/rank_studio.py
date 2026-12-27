"""Launch the local Rank Studio without a cross-origin Viewer request."""

import argparse
import hashlib
import json
import re
import secrets
import socket
import sys
import time
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
# Keep an unpacked kit unchanged and prefer its matching source over an unrelated install.
sys.dont_write_bytecode = True
if (ROOT / "src" / "usage_frequency" / "__init__.py").is_file():
    sys.path.insert(0, str(ROOT / "src"))

from usage_frequency.profiles import language_profile
from usage_frequency.transport import RateLimited, Transport, TransportError, _reject_constant, _validate_url
from usage_frequency.viewer import literal_queries, plan, validate_batch


CORPORA = frozenset(("en", "zh", "fr", "de", "es", "it", "ru", "iw"))
STUDIO = "/docs/i18n/studio.html"
ASSETS = frozenset(f"/docs/i18n/{name}" for name in (
    "studio.html", "studio.js", "studio-input.js", "studio-chart.js", "studio-labels.js", "studio.css",
    "studio-variants.js", "topic-variants-data.js", "data/topic-variants.csv",
    "pair-values.js", "season-model.js", "guide.css", "english.css", "topics-data.js", "seasons-data.js",
    "english-four.js", "lab-data.js", "data/topics.csv", "data/seasons.csv", "data/english-four.csv",
)) | {"/docs/studio.md", "/docs/topic-review.csv"}
CONTENT_TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript",
                 ".md": "text/plain", ".csv": "text/csv"}
MAX_INPUT = 16_384
MAX_REJECT_DRAIN = 65_536
REJECT_DRAIN_SECONDS = 0.1
MAX_UPSTREAM = 1_048_576
MAX_STATIC = 4_194_304
FIELDS = {"corpus", "terms", "start", "end"}


class InputError(ValueError):
    """A studio request does not conform to the local API."""


class RequestTooLarge(InputError):
    """The request body exceeds the size limit."""


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise InputError("Duplicate JSON field.")
    return result


def request_data(body):
    if not isinstance(body, dict) or body.keys() != FIELDS:
        raise InputError("Expected exactly corpus, terms, start and end.")
    corpus, terms, start, end = (body[key] for key in ("corpus", "terms", "start", "end"))
    if not isinstance(corpus, str) or corpus not in CORPORA:
        raise InputError("Choose one of the eight supported current corpora.")
    if type(start) is not int or type(end) is not int or not 1800 <= start <= end <= 2022:
        raise InputError("Choose an inclusive year window within 1800–2022.")
    if not isinstance(terms, list) or not 4 <= len(terms) <= 20:
        raise InputError("Provide 4–20 exact terms.")
    if any(not isinstance(term, str) or not term or term.startswith("[") for term in terms):
        raise InputError("Use plain literal terms, without Viewer operators.")
    if len({unicodedata.normalize("NFC", term) for term in terms}) != len(terms):
        raise InputError("Provide distinct exact terms.")
    return corpus, terms, start, end


def query_batches(corpus, terms, start, end):
    profile = language_profile(corpus, normalization="none")
    try:
        requested = literal_queries(terms=terms, profile=profile)
    except ValueError as exc:
        raise InputError("Use distinct literal words or phrases with single spaces or hyphens.") from exc
    for size in range(8, 0, -1):
        try:
            batches = list(plan(requested, corpus, start, end, profile.control, size, profile=profile))
        except ValueError:
            continue
        return profile.control, requested, batches
    raise InputError("The query is too long or the terms map to ambiguous Viewer labels.")


def retrieve(body, client):
    corpus, terms, start, end = request_data(body)
    control, requested, batches = query_batches(corpus, terms, start, end)
    sentinel = None
    values, sources = {}, []
    deadline = time.monotonic() + 60
    for url, labels in batches:
        if time.monotonic() >= deadline:
            raise TransportError("Viewer request deadline exceeded.")
        blob, metadata = client.get(url)
        sha256 = hashlib.sha256(blob).hexdigest()
        if metadata.get("url") != url or metadata.get("sha256") != sha256:
            raise TransportError("Viewer response digest mismatch.")
        resolved = validate_batch(blob, labels, start, end, control, sentinel)
        sentinel = resolved[control]
        values.update(resolved)
        sources.append(dict(url=url, sha256=sha256))
    rows = []
    for i, year in enumerate(range(start, end + 1)):
        rows.append([year, *(str(values[q.label][i]) if q.label in values else None for q in requested)])
    return dict(terms=terms, corpus=corpus, rows=rows, sources=sources)


class BoundedResponse:
    def __init__(self, response):
        self.response = response
        self.status = response.status
        self.headers = response.headers

    def __enter__(self):
        self.response.__enter__()
        return self

    def __exit__(self, *args):
        return self.response.__exit__(*args)

    def read(self):
        chunks = bytearray()
        deadline = time.monotonic() + 12
        while len(chunks) <= MAX_UPSTREAM:
            if time.monotonic() >= deadline:
                raise TimeoutError("Viewer body deadline exceeded")
            part = self.response.read1(min(65_536, MAX_UPSTREAM + 1 - len(chunks)))
            if not part:
                return bytes(chunks)
            chunks.extend(part)
        raise TransportError("Viewer response is too large.")


class BoundedOpener:
    def __init__(self, opener):
        self.opener = opener

    def open(self, url, *, timeout):
        return BoundedResponse(self.opener.open(url, timeout=timeout))


class StudioTransport(Transport):
    """Use shared spacing and cooldown without the inherited on-disk cache."""

    def __init__(self):
        super().__init__(Path("."), delay=2.1, timeout=8, retries=1)
        self._opener = BoundedOpener(self._opener)

    def get(self, url):
        _validate_url(url)
        raw, _ = self._fetch(url)
        return raw, {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}


def static_file(root, route):
    if route not in ASSETS and not re.fullmatch(r"/docs/[A-Za-z0-9_-]+\.css", route):
        return None
    path = root / route[1:]
    try:
        if path.resolve(strict=True) == path and path.is_file() and path.stat().st_size <= MAX_STATIC:
            return path
    except OSError:
        pass
    return None


class StudioServer(HTTPServer):
    def __init__(self, *, port=0, root=ROOT, client=None):
        self.root = Path(root).resolve()
        self.client = StudioTransport() if client is None else client
        self.token = secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), StudioHandler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"

    def handle_error(self, request, client_address):
        # Never echo HTTP input or a Viewer URL to the local console.
        pass


class StudioHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_message(self, *_args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.payload(code, dict(error="Invalid or unsupported local request."))

    def headers_are(self, name, value):
        return self.headers.get_all(name) == [value]

    def send_bytes(self, status, data, content_type, *, location=None):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        if location is not None:
            self.send_header("Location", location)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def payload(self, status, value):
        self.send_bytes(status, json.dumps(value, ensure_ascii=False).encode("utf8"), "application/json")

    def reject(self, status, message):
        self.payload(status, dict(error=message))
        if self.command == "POST":
            self.finish_rejected_post()

    def finish_rejected_post(self):
        # Deliver the response before discarding unread input. Closing with unread
        # data can reset the connection and erase the response on Windows.
        try:
            self.connection.shutdown(socket.SHUT_WR)
            remaining = self.body_remaining
            if remaining is None or not 0 < remaining <= MAX_REJECT_DRAIN:
                return
            deadline = time.monotonic() + REJECT_DRAIN_SECONDS
            while remaining:
                wait = deadline - time.monotonic()
                if wait <= 0:
                    return
                self.connection.settimeout(wait)
                chunk = self.rfile.read1(min(remaining, MAX_INPUT))
                if not chunk:
                    return
                remaining -= len(chunk)
        except OSError:
            pass

    def valid_host(self):
        return self.headers_are("Host", self.server.host)

    def do_GET(self):
        if not self.valid_host():
            return self.reject(403, "Unexpected local host.")
        if self.path == "/api/capabilities":
            origins = self.headers.get_all("Origin")
            fetch_site = self.headers.get_all("Sec-Fetch-Site")
            if origins != [self.server.origin] and not (origins is None and fetch_site == ["same-origin"]):
                return self.reject(403, "Open the studio in this local tab first.")
            return self.payload(200, dict(studio=1, token=self.server.token))
        parts = urlsplit(self.path)
        if parts.scheme or parts.netloc or not self.path.startswith("/") or self.path.startswith("//"):
            return self.reject(404, "Unknown studio resource.")
        if parts.path in ("/", "/studio.html"):
            query = "?" + parts.query if parts.query and not re.search(r"[\x00-\x20\x7f]", parts.query) else ""
            return self.send_bytes(302, b"", "text/plain", location=STUDIO + query)
        file = static_file(self.server.root, parts.path)
        if file is None:
            return self.reject(404, "Unknown studio resource.")
        with file.open("rb") as stream:
            data = stream.read(MAX_STATIC + 1)
        if len(data) > MAX_STATIC:
            return self.reject(404, "Unknown studio resource.")
        return self.send_bytes(200, data, CONTENT_TYPES[file.suffix])

    def declared_body_size(self):
        lengths = self.headers.get_all("Content-Length") or []
        if self.headers.get_all("Transfer-Encoding") or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,8}", lengths[0]):
            return None
        return int(lengths[0])

    def read_json(self):
        size = self.body_remaining
        if size is None:
            raise InputError("Provide a bounded JSON request body.")
        if size > MAX_INPUT:
            raise RequestTooLarge("The request is too large.")
        try:
            raw = bytearray()
            deadline = time.monotonic() + 5
            while len(raw) < size:
                if time.monotonic() >= deadline:
                    raise InputError("Request body deadline exceeded.")
                chunk = self.rfile.read1(size - len(raw))
                if not chunk:
                    raise InputError("Incomplete JSON body.")
                raw.extend(chunk)
                self.body_remaining -= len(chunk)
            return json.loads(raw.decode("utf8"), object_pairs_hook=unique_object, parse_constant=_reject_constant)
        except (UnicodeError, ValueError, TimeoutError, RecursionError) as exc:
            raise InputError("Invalid JSON request body.") from exc

    def do_POST(self):
        self.body_remaining = self.declared_body_size()
        if not self.valid_host() or not self.headers_are("Origin", self.server.origin):
            return self.reject(403, "Unexpected local origin or host.")
        if self.path != "/api/ranks":
            return self.reject(404, "Unknown studio API.")
        tokens = self.headers.get_all("X-Ngram-Token") or []
        if len(tokens) != 1 or not tokens[0].isascii() or not secrets.compare_digest(tokens[0], self.server.token):
            return self.reject(403, "Refresh the studio to start a local session.")
        types = self.headers.get_all("Content-Type") or []
        if len(types) != 1 or types[0].partition(";")[0].strip().lower() != "application/json":
            return self.reject(415, "Send application/json.")
        try:
            body = self.read_json()
            result = retrieve(body, self.server.client)
        except RequestTooLarge as exc:
            return self.reject(413, str(exc))
        except InputError as exc:
            return self.reject(400, str(exc))
        except RateLimited:
            return self.reject(429, "Google Books paused retrieval. Close the launcher and try again later.")
        except (TransportError, ValueError, OSError, TypeError, RecursionError):
            return self.reject(502, "Google Books did not return a verified response.")
        return self.payload(200, result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Print the local URL without opening a tab")
    parser.add_argument("--port", type=int, default=0, help="Loopback port, default chosen by the system")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("Port must be within 0–65535")
    with StudioServer(port=args.port) as server:
        url = server.origin + STUDIO
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
