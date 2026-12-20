"""Reuse one family from an offline-verified usage-frequency Viewer run."""

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path

from .api import analyze
from .inputs import integer_year


def _sha(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class _ViewerSnapshot:
    manifest_bytes: bytes
    manifest_sha: str
    annual_text: str

    @property
    def manifest(self):
        return json.loads(self.manifest_bytes)

    def rows(self):
        return csv.DictReader(io.StringIO(self.annual_text, newline=""))


def _verify(directory):
    try:
        from usage_frequency import verify
    except ImportError as error:
        raise ValueError("Viewer mode requires the usage-frequency package with offline verify support") from error

    manifest_file = directory / "manifest.json"
    try:
        manifest_bytes = manifest_file.read_bytes()
        verify(directory)
        manifest = json.loads(manifest_bytes)
        annual = (directory / "annual.csv").read_bytes()
        if manifest_file.read_bytes() != manifest_bytes or _sha(annual) != manifest["sha256"]["annual.csv"]:
            raise ValueError("Manifest or annual ledger changed during verification")
        return _ViewerSnapshot(manifest_bytes, _sha(manifest_bytes), annual.decode("utf-8"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"Cannot verify usage-frequency Viewer run: {error}") from error


def analyze_viewer(directory, *, family, endpoint, start_year=None, top_k=None, c=.5, lags=(1,), stride=1):
    """Analyze one declared x+y family using the verified annual fraction column.

    The source directory is read only. The optional ``usage_frequency.verify``
    dependency replays its exported responses offline. The returned dynamics
    report includes the source manifest digest and selected channel provenance.
    """
    return _analyze_viewer(_verify(Path(directory)), family=family, endpoint=endpoint,
                           start_year=start_year, top_k=top_k, c=c, lags=lags, stride=stride)


def _analyze_viewer(snapshot, *, family, endpoint, start_year, top_k, c, lags, stride):
    manifest = snapshot.manifest
    config = manifest["config"]
    if (manifest["schema"] != "usage-frequency/viewer/1" or config["units"] != "fraction_by_query_order"
            or type(config["smoothing"]) is not int or config["smoothing"] != 0):
        raise ValueError("Viewer mode requires unsmoothed fraction_by_query_order annual observations")
    if family not in config["families"]:
        raise ValueError(f"Viewer family {family!r} is not declared in the verified manifest")

    first, last = config["start_year"], config["end_year"]
    start = first if start_year is None else integer_year(start_year)
    end = integer_year(endpoint)
    if not first <= start <= end <= last:
        raise ValueError(f"Requested Viewer window must be within the verified calendar {first}–{last}")

    x, y = family.split("+")
    closed, hyphen, opened = x + y, f"{x}-{y}", f"{x} {y}"
    literal = f"{x} - {y}"
    channels = {
        "closed": dict(variant=closed, expression=closed, label=closed),
        "hyphen": dict(variant=hyphen, expression=f"[{literal}]", label=literal),
        "open": dict(variant=opened, expression=opened, label=opened),
    }
    records = []
    for row in snapshot.rows():
        if row["key"] != family or row["channel"] not in channels:
            continue
        channel = channels[row["channel"]]
        if (row["expression"], row["label"], row["corpus"]) != (channel["expression"], channel["label"], config["corpus"]):
            raise ValueError("Verified Viewer channel differs from its registered expression, label or corpus")
        channel["response_sha256"] = row["response_sha256"]
        year = integer_year(row["year"])
        if start <= year <= end:
            records.append(dict(group=family, year=year, variant=channel["variant"], frequency=row["fraction"] or None))

    if len(records) != len(channels) * (end - start + 1):
        raise ValueError("Incomplete primary channels for the selected Viewer family")
    report = analyze(records, endpoint=end, start_year=start, top_k=top_k, c=c, lags=lags, stride=stride)
    report["viewer_source"] = dict(
        schema=manifest["schema"], version=manifest["version"], manifest_sha256=snapshot.manifest_sha,
        annual_sha256=manifest["sha256"]["annual.csv"], family=family, corpus=config["corpus"],
        units=config["units"], smoothing=config["smoothing"], start_year=first, end_year=last, channels=channels,
    )
    return report
