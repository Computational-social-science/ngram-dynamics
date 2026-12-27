"""Reuse term groups or a family from an offline-verified usage-frequency Viewer run."""

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import datetime
import math
from pathlib import Path

from .api import analyze
from .inputs import integer_year, parse_roster
from .sources import require_comparable


def _sha(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class _ViewerSnapshot:
    manifest_bytes: bytes
    manifest_sha: str
    annual_text: str
    acquisition: dict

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
        counts = verify(directory)
        manifest = json.loads(manifest_bytes)
        annual = (directory / "annual.csv").read_bytes()
        if manifest_file.read_bytes() != manifest_bytes or _sha(annual) != manifest["sha256"]["annual.csv"]:
            raise ValueError("Manifest or annual ledger changed during verification")
        acquisition = counts.acquisition
        if acquisition["requests_ledger_sha256"] != manifest["sha256"]["requests.jsonl"]:
            raise ValueError("Request ledger changed during verification")
        return _ViewerSnapshot(manifest_bytes, _sha(manifest_bytes), annual.decode("utf-8"), acquisition)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"Cannot verify usage-frequency Viewer run: {error}") from error


def analyze_viewer(directory, *, family=None, terms=None, endpoint, start_year=None, top_k=None,
                   c=.5, lags=(1,), stride=1, pairs="all", rank_evidence=False, relative_error=None,
                   strict_capture_hours=None, require_common_denominator=False):
    """Analyze one x+y family or declared term groups from a verified archive.

    terms is a sequence (group name defaults to corpus) or a mapping from
    group names to candidate declarations. Profiled lookup also accepts unambiguous
    normalization aliases. Results always use the archive's original, case-sensitive keys.
    A strict capture requires a uniform cache mode, a positive control throughout
    the requested window and no more than the supplied elapsed hours.

    The source directory is read only. The optional ``usage_frequency.verify``
    dependency replays its exported responses offline. The returned dynamics
    report includes the source manifest digest and selected channel provenance.
    """
    return _analyze_viewer(_verify(Path(directory)), family=family, endpoint=endpoint,
                           start_year=start_year, top_k=top_k, c=c, lags=lags, stride=stride,
                           terms=terms, pairs=pairs, rank_evidence=rank_evidence, relative_error=relative_error,
                           strict_capture_hours=strict_capture_hours,
                           require_common_denominator=require_common_denominator)


def _term_selection(config, terms, profile):
    roster = terms if isinstance(terms, dict) else {config["corpus"]: terms}
    policy = profile.normalization if profile else "NFC"
    groups, relations = parse_roster(roster, policy)
    identity = profile.term if profile else str
    registered = {}
    for key in config["terms"]:
        registered.setdefault(identity(key), []).append(key)
    aliases = {}
    selected = {}
    for name, keys in groups.items():
        raw = []
        for key in keys:
            matches = registered.get(identity(key), [])
            if len(matches) != 1:
                raise ValueError(f"Expected one term declared in the verified manifest for {key!r}")
            raw.append(matches[0])
            if key != matches[0]:
                aliases[key] = matches[0]
        selected[name] = dict(variants=raw, relation=relations[name]) if name in relations else raw
    resolved, _ = parse_roster(selected, policy)
    return resolved, selected, aliases


def _resolve_pairs(pairs, aliases):
    if not aliases or not isinstance(pairs, (list, tuple)):
        return pairs
    resolved = []
    for triple in pairs:
        if not isinstance(triple, (list, tuple)) or len(triple) != 3 or not all(isinstance(x, str) for x in triple):
            raise ValueError("Expected (group, first, second) triples")
        name, a, b = triple
        resolved.append((name, aliases.get(a, a), aliases.get(b, b)))
    return resolved


def _term_records(snapshot, groups, start, end, profile):
    requested = {}
    for name, variants in groups.items():
        for term in variants:
            requested.setdefault(term, []).append(name)
    records, channels = [], {}
    for row in snapshot.rows():
        key = row["key"]
        if row["channel"] != "term" or key not in requested:
            continue
        year = integer_year(row["year"])
        if start <= year <= end:
            channels[key] = {k: row[k] for k in ("expression", "label", "response_sha256")}
            channels[key]["normalized"] = profile.term(key) if profile else key
            for name in requested[key]:
                records.append(dict(group=name, year=year, variant=key, frequency=row["fraction"] or None))
    if len(records) != sum(map(len, groups.values())) * (end - start + 1):
        raise ValueError("Incomplete Viewer term channels")
    for variants in groups.values():
        if len({channels[v]["label"] for v in variants}) != len(variants):
            raise ValueError("Two terms in a group map to the same Viewer label")
    return records, channels


def _check_capture(acquisition, start, end, hours):
    if hours is None:
        return
    if type(hours) not in (int, float) or not math.isfinite(hours) or hours < 0:
        raise ValueError("Strict capture hours must be finite and nonnegative")
    span = datetime.fromisoformat(acquisition["utc_end"]) - datetime.fromisoformat(acquisition["utc_start"])
    if acquisition["mixed_cache"] or span.total_seconds() / 3600 > hours:
        raise ValueError("Strict capture requires one cache mode within the specified time span")
    if any(start <= year <= end for year in acquisition["zero_control_years"]):
        raise ValueError("Strict capture requires a positive control in every selected year")


def _calendar(manifest, family, terms, start_year, endpoint):
    config = manifest["config"]
    if (manifest["schema"] != "usage-frequency/viewer/1" or config["units"] != "fraction_by_query_order"
            or type(config["smoothing"]) is not int or config["smoothing"] != 0):
        raise ValueError("Viewer mode requires unsmoothed fraction_by_query_order annual observations")
    if (family is None) == (terms is None):
        raise ValueError("Supply exactly one of family or terms")
    if family is not None and family not in config["families"]:
        raise ValueError(f"Viewer family {family!r} is not declared in the verified manifest")

    first, last = config["start_year"], config["end_year"]
    start = first if start_year is None else integer_year(start_year)
    end = integer_year(endpoint)
    if not first <= start <= end <= last:
        raise ValueError(f"Requested Viewer window must be within the verified calendar {first}–{last}")
    return start, end


def _analyze_viewer(snapshot, *, family, endpoint, start_year, top_k, c, lags, stride,
                    terms=None, pairs="all", rank_evidence=False, relative_error=None,
                    strict_capture_hours=None, require_common_denominator=False):
    from usage_frequency.profiles import from_config

    manifest = snapshot.manifest
    config = manifest["config"]
    profile = from_config(config)
    start, end = _calendar(manifest, family, terms, start_year, endpoint)
    if type(require_common_denominator) is not bool:
        raise ValueError("require_common_denominator must be boolean")
    _check_capture(snapshot.acquisition, start, end, strict_capture_hours)

    selected, aliases = None, {}
    if terms is not None:
        groups, selected, aliases = _term_selection(config, terms, profile)
        records, channels = _term_records(snapshot, groups, start, end, profile)
        pairs = _resolve_pairs(pairs, aliases)
    else:
        records, channels = _family_records(snapshot, config, family, start, end)
    report = analyze(records, endpoint=end, start_year=start, top_k=top_k, c=c, lags=lags, stride=stride,
                     pairs=pairs, rank_evidence=rank_evidence, relative_error=relative_error,
                     roster=selected, normalization=profile.normalization if profile else "NFC")
    for group in report["groups"]:
        group["comparability"] = dict(status="unknown", basis="viewer_fractions")
    if require_common_denominator:
        require_comparable(report)
    report["viewer_source"] = dict(
        schema=manifest["schema"], version=manifest["version"], manifest_sha256=snapshot.manifest_sha,
        annual_sha256=manifest["sha256"]["annual.csv"], family=family, corpus=config["corpus"],
        units=config["units"], smoothing=config["smoothing"], channels=channels,
        start_year=config["start_year"], end_year=config["end_year"],
        acquisition=snapshot.acquisition, control=config["control"], case_sensitive=True,
        denominator="fraction_by_query_order", common_count_denominator_verified=False,
    )
    source = report["viewer_source"]
    if terms is not None:
        source["term_groups"] = groups
    if aliases:
        source["requested_to_raw"] = aliases
    if "profile" in config:
        source["profile"] = config["profile"]
    for channel in channels.values():
        channel["label_tokens"] = len(channel["label"].split())
        channel["effective_order"] = None
    return report


def _family_records(snapshot, config, family, start, end):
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
    return records, channels
