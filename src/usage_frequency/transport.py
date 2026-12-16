"""Rate-limited retrieval and byte-preserving cache for Google Books Ngrams."""

import hashlib
import json
import math
import os
import re
import socket
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


class OfflineMiss(RuntimeError):
    """The requested URL has no cached response."""


class CacheCorruption(RuntimeError):
    """A cached response cannot be verified."""


class TransportError(RuntimeError):
    """The service failed to provide an acceptable response."""


class RateLimited(TransportError):
    """The service rejected further retrieval."""

    def __init__(self, retry_after):
        self.retry_after = retry_after
        detail = f" Retry-After is {retry_after:g} seconds." if retry_after is not None else ""
        super().__init__("Google Books returned HTTP 429. Further requests are blocked." + detail)


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _validate_url(url):
    if not isinstance(url, str) or not url or any(not 33 <= ord(c) <= 126 for c in url):
        raise ValueError("Expected an encoded Google Books Ngrams URL")
    parts = urlsplit(url)
    if (parts.scheme, parts.netloc, parts.path) != (
        "https", "books.google.com", "/ngrams/json"
    ) or not parts.query or "#" in url or "\\" in url or re.search(r"%(?![0-9a-fA-F]{2})", url):
        raise ValueError("Expected https://books.google.com/ngrams/json with a query")


def _reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def _unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON field")
    return obj


def _validate_body(raw):
    value = json.loads(raw, parse_constant=_reject_constant, object_pairs_hook=_unique_object)
    if not isinstance(value, list):
        raise ValueError("Expected a JSON array")


def _atomic_write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def _retry_after(headers):
    if not headers or not (value := headers.get("Retry-After")):
        return None
    value = value.strip()
    try:
        if value.isascii() and value.isdecimal():
            wait = float(value)
        else:
            stamp = parsedate_to_datetime(value)
            if stamp.tzinfo is None:
                return None
            wait = (stamp - datetime.now(timezone.utc)).total_seconds()
        return max(0.0, wait) if math.isfinite(wait) else None
    except (TypeError, ValueError, OverflowError):
        return None


class Transport:
    """GET archives with a URL index, SHA-256 objects and per-instance spacing."""

    def __init__(self, cache: Path, *, offline=False, refresh=False, delay=2.1, timeout=25, retries=2):
        if offline and refresh:
            raise ValueError("Offline mode cannot refresh responses")
        if not math.isfinite(delay) or delay < 0 or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Delay must be nonnegative and timeout must be positive")
        if type(retries) is not int or retries < 0:
            raise ValueError("Retries must be a nonnegative integer")
        self.cache = Path(cache)
        self.offline = offline
        self.refresh = refresh
        self.delay = delay
        self.timeout = timeout
        self.retries = retries
        self._opener = build_opener(_RejectRedirects())
        self._ready_at = 0.0
        self._blocked = None

    def _object(self, sha):
        return self.cache / "objects" / f"{sha}.json"

    def _cached(self, index, url):
        try:
            pointer = index.read_bytes()
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise CacheCorruption("URL index cannot be read") from exc
        try:
            meta = json.loads(pointer, object_pairs_hook=_unique_object)
            sha = meta["sha256"]
            timestamp = datetime.fromisoformat(meta["utc"])
            if meta["url"] != url or not re.fullmatch(r"[0-9a-f]{64}", sha) or timestamp.utcoffset() is None:
                raise ValueError("Invalid index metadata")
            raw = self._object(sha).read_bytes()
            if _sha(raw) != sha:
                raise ValueError("Cache object's bytes differ from its digest")
            _validate_body(raw)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise CacheCorruption("Cached response failed verification") from exc
        return raw, dict(url=url, sha256=sha, utc=meta["utc"], cached=True, attempts=0)

    def _fetch(self, url):
        if self._blocked is not None:
            raise RateLimited(self._blocked["retry_after"])
        for attempt in range(1, self.retries + 2):
            wait = self._ready_at - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            retry_after = None
            try:
                with self._opener.open(url, timeout=self.timeout) as response:
                    if response.status != 200:
                        raise HTTPError(url, response.status, "Unexpected status", response.headers, None)
                    raw = response.read()
                _validate_body(raw)
                return raw, attempt
            except HTTPError as exc:
                status = exc.code
                retry_after = _retry_after(exc.headers)
                exc.close()
                if status == 429:
                    self._blocked = {"retry_after": retry_after}
                    raise RateLimited(retry_after) from exc
                if not 500 <= status <= 599 or retry_after is not None and retry_after > 60:
                    raise TransportError(f"Google Books returned HTTP {status}") from exc
                failure = exc
            except (URLError, TimeoutError, ConnectionError, socket.gaierror, IncompleteRead) as exc:
                failure = exc
            except ValueError as exc:
                raise TransportError("Google Books response is not a valid JSON array") from exc
            finally:
                self._ready_at = time.monotonic() + self.delay
            if attempt > self.retries:
                raise TransportError(f"Google Books request failed after {attempt} attempts") from failure
            backoff = 2 ** min(attempt - 1, 4)
            self._ready_at = max(self._ready_at, time.monotonic() + max(backoff, retry_after or 0))

    def get(self, url: str, *, validate=None) -> tuple[bytes, dict]:
        """Retrieve bytes, checking application semantics before publishing a new cache entry."""
        _validate_url(url)
        index = self.cache / "urls" / f"{_sha(url.encode('ascii'))}.json"
        existing = self._cached(index, url)
        if existing is not None and not self.refresh:
            if validate is not None:
                validate(existing[0])
            return existing
        if self.offline:
            raise OfflineMiss("No cached response for the requested Google Books URL")
        raw, attempts = self._fetch(url)
        if validate is not None:
            validate(raw)
        sha = _sha(raw)
        obj = self._object(sha)
        try:
            previous = obj.read_bytes()
        except FileNotFoundError:
            _atomic_write(obj, raw)
        else:
            if previous != raw:
                raise CacheCorruption("Content-addressed cache object differs from the response")
        meta = dict(url=url, sha256=sha, utc=datetime.now(timezone.utc).isoformat())
        _atomic_write(index, json.dumps(meta, ensure_ascii=True).encode("utf-8") + b"\n")
        return raw, dict(meta, cached=False, attempts=attempts)
