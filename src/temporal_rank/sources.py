"""Read four-column observations and bind a guide CSV to its source declaration."""

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from .api import analyze
from .inputs import FIELDS, integer_year, parse_roster


def _object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate field in observation metadata")
    return result


def _invalid_number(value):
    raise ValueError(f"Non-finite JSON number: {value}")


def _json(raw):
    value = json.loads(raw, object_pairs_hook=_object, parse_constant=_invalid_number)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def read_roster(path):
    """Read declarations without silently overwriting duplicate group names."""
    return None if path is None else _json(Path(path).read_bytes())


def csv_records(stream):
    """Read long-format CSV, distinguishing a blank value from a truncated row."""
    reader = csv.DictReader(stream, strict=True)
    if sorted(reader.fieldnames or []) != sorted(FIELDS):
        raise ValueError("CSV header must contain group, year, variant and frequency exactly once")
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Incomplete or overlong CSV row at line {reader.line_num}")
        yield row


def require_comparable(report):
    """Reject any group without a verified common annual count denominator."""
    groups = report["groups"]
    unsupported = [g["group"] for g in groups if g["comparability"]["status"] != "verified"]
    if not groups or unsupported:
        raise ValueError(f"Common annual count denominator not verified for groups {unsupported!r}")


def _case(raw, digest):
    cases = _json(raw).get("cases")
    if not isinstance(cases, list) or any(not isinstance(case, dict) for case in cases):
        raise ValueError("Expected a list of CSV sources in 'cases'")
    matches = [case for case in cases if case.get("csv_sha256") == digest]
    if len(matches) != 1:
        raise ValueError("Expected exactly one source matching the CSV digest")
    case = matches[0]
    for name in ("raw_sha256", "annual_sha256", "manifest_sha256"):
        if not isinstance(case.get(name), str) or not re.fullmatch("[0-9a-f]{64}", case[name]):
            raise ValueError(f"Invalid source digest: {name}")
    return case


def _source_roster(case, normalization):
    corpus, control = case.get("corpus"), case.get("control")
    if not all(isinstance(x, str) and x.strip() for x in (corpus, control)):
        raise ValueError("A source needs a corpus and positive control")
    terms = case.get("terms")
    groups, _ = parse_roster({corpus: terms}, normalization)
    if any("," in key for key in [*terms, control]) or control in terms:
        raise ValueError("Ambiguous literal terms or control in CSV source")
    return groups


def _check_query(case):
    first, last = case.get("year_start"), case.get("year_end")
    if (type(first) is not int or type(last) is not int or not 1800 <= first <= last <= 2022
            or type(case.get("smoothing")) is not int or case["smoothing"] != 0):
        raise ValueError("Expected a valid unsmoothed source calendar")
    if not isinstance(case.get("request_url"), str):
        raise ValueError("Missing Viewer request URL")
    url = urlsplit(case["request_url"])
    query = parse_qs(url.query, strict_parsing=True, keep_blank_values=True, errors="strict")
    expected = dict(content=[",".join([*case["terms"], case["control"]])],
                    year_start=[str(first)], year_end=[str(last)], corpus=[case["corpus"]], smoothing=["0"])
    if ((url.scheme, url.netloc, url.path, url.fragment) != ("https", "books.google.com", "/ngrams/json", "")
            or query != expected):
        raise ValueError("Source request disagrees with its declared terms, control, corpus or calendar")
    return first, last


def _bound_records(stream, case, first, last):
    # Duplicate cells and undeclared variants are rejected in inputs.panel.
    # Requiring every grid cell also catches an entirely absent declared key.
    size = 0
    for row in csv_records(stream):
        if not first <= integer_year(row["year"]) <= last:
            raise ValueError("CSV year outside the declared source calendar")
        size += 1
        yield row
    if size != len(case["terms"]) * (last - first + 1):
        raise ValueError("Incomplete calendar for this guide CSV source")


def _bound_analysis(data, metadata, *, endpoint, start_year, roster, normalization, **options):
    case = _case(metadata, sha256(data).hexdigest())
    expected = _source_roster(case, normalization)
    first, last = _check_query(case)
    start = first if start_year is None else integer_year(start_year)
    if not first <= start <= integer_year(endpoint) <= last:
        raise ValueError("Requested window must lie within the declared CSV source calendar")
    if roster is None:
        roster = expected
    declared, _ = parse_roster(roster, normalization)
    if declared.keys() != expected.keys() or set(declared[case["corpus"]]) != set(case["terms"]):
        raise ValueError("Declared roster differs from the bound CSV source")
    with StringIO(data.decode("utf-8-sig"), newline="") as stream:
        report = analyze(_bound_records(stream, case, first, last), endpoint=endpoint, start_year=start,
                         roster=roster, normalization=normalization, **options)
    source = {name: case[name] for name in (
        "csv_sha256", "manifest_sha256", "raw_sha256", "annual_sha256", "corpus", "terms",
        "year_start", "year_end", "smoothing", "request_url", "control")}
    source.update(sources_sha256=sha256(metadata).hexdigest(), units="fraction_by_query_order",
                  raw_response_verified=False, common_count_denominator_verified=False)
    report["csv_source"] = source
    report["groups"][0]["comparability"] = dict(status="unknown", basis="viewer_fractions")
    return report


def analyze_csv(path, *, endpoint, start_year=None, sources=None, sources_sha256=None, roster=None,
                normalization="NFC", require_common_denominator=False, **options):
    """Analyze a CSV, optionally checking its bytes and calendar against a guide sources.json.

    The source record describes a Viewer request. Its digests bind the supplied files
    but do not authenticate an absent raw response or identify the provider's tokenizer.
    """
    if type(require_common_denominator) is not bool:
        raise ValueError("require_common_denominator must be boolean")
    if sources_sha256 is not None and sources is None:
        raise ValueError("A sources_sha256 pin requires a sources.json file")
    kwargs = dict(endpoint=endpoint, start_year=start_year, roster=roster, normalization=normalization)
    if sources is None:
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            report = analyze(csv_records(stream), **kwargs, **options)
    else:
        metadata = Path(sources).read_bytes()
        if sources_sha256 is not None and sha256(metadata).hexdigest() != sources_sha256:
            raise ValueError("Unexpected sources.json digest")
        report = _bound_analysis(Path(path).read_bytes(), metadata, **kwargs, **options)
    if require_common_denominator:
        require_comparable(report)
    return report
