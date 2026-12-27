"""Build or verify the offline language-lab data from fixed Viewer archives."""

import argparse
import csv
import hashlib
import io
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ngram_dynamics import analyze_csv, verify
from usage_frequency.profiles import EDITIONS

ROOT = Path(__file__).resolve().parents[1]
SOURCES = Path("docs/i18n/data/sources.json")
# Pre-existing current capture pin in docs/multilingual-observations.md.
SOURCES_SHA256 = "9ec72d9db88f8f6f3c50367a5e943dabb1a2142b9f53854b0f8e19818bc8c482"
CHECKS = Path("docs/edition-checks.json")
OUTPUT = Path("docs/i18n/lab-data.js")
PREFIX = b"window.NGRAM_LAB_DATA = "
EDITIONS_ORDER = ("current", "2019", "2012")
CASES = {
    "en": ("en", "the", 1900, "color", "colour"),
    "zh-CN": ("zh", "\u7684", 1970, "\u7535\u8111", "\u8ba1\u7b97\u673a"),
    "fr": ("fr", "le", 1900, "cl\u00e9", "clef"),
    "de": ("de", "der", 1900, "Stra\u00dfe", "Strasse"),
    "es": ("es", "el", 1900, "solo", "s\u00f3lo"),
    "it": ("it", "il", 1970, "computer", "calcolatore"),
    "ru": ("ru", "\u0438", 1970, "\u043a\u043e\u043c\u043f\u044c\u044e\u0442\u0435\u0440", "\u042d\u0412\u041c"),
    "he": ("iw", "\u05e9\u05dc", 1970, "\u05d8\u05dc\u05d5\u05d5\u05d9\u05d6\u05d9\u05d4", "\u05d8\u05dc\u05d5\u05d9\u05d6\u05d9\u05d4"),
}
HISTORY_SHA256 = "d5fa2b0ce9fcd7ab7b7ac3db5a0a6dee17a1abeb42a151cc2c3501b2fc25d3e0"
SHA_KEYS = ("raw_sha256", "manifest_sha256", "annual_sha256")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_fields(items):
    result = dict(items)
    require(len(result) == len(items), "Duplicate JSON field")
    return result


def load_json(data):
    return json.loads(data, object_pairs_hook=unique_fields)


def render(payload):
    return PREFIX + json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf8") + b";\n"


def decode(data):
    require(data.startswith(PREFIX) and data.endswith(b";\n"), "Invalid lab comparison data wrapper")
    payload = load_json(data[len(PREFIX):-2])
    require(render(payload) == data, "Noncanonical lab data bytes")
    return payload


def check_request(url, corpus, terms, start, end):
    parts = urlsplit(url)
    expected = dict(content=[",".join(terms)], corpus=[corpus], year_start=[str(start)],
                    year_end=[str(end)], smoothing=["0"])
    require((parts.scheme, parts.netloc, parts.path, parts.fragment) ==
            ("https", "books.google.com", "/ngrams/json", "")
            and parse_qs(parts.query, keep_blank_values=True, strict_parsing=True) == expected,
            f"Unexpected Viewer request for {corpus} {start}–{end}")


def check_source(source):
    for field in SHA_KEYS:
        require(re.fullmatch(r"[0-9a-f]{64}", source[field]), f"Invalid {field}")
    require(datetime.fromisoformat(source["retrieved_utc"]).utcoffset() == timedelta(0),
            "Source capture time must be UTC")


def dense_rows(cells, terms, start, end):
    lookup = {}
    for year, term, text in cells:
        require(type(year) is int and start <= year <= end and term in terms, "Unexpected annual cell")
        require((year, term) not in lookup, "Duplicate annual cell")
        if text not in (None, ""):
            require(isinstance(text, str) and NUMBER.fullmatch(text) and 0 <= Decimal(text) <= 1,
                    "Invalid original Viewer fraction")
        lookup[year, term] = None if text == "" else text
    require(len(lookup) == (end - start + 1) * len(terms), "Incomplete annual cell grid")
    return [[year, *(lookup[year, term] for term in terms)] for year in range(start, end + 1)]


def identity(language, edition):
    corpus, control, start, *terms = CASES[language]
    code, tag, end = (corpus, "", 2022) if edition == "current" else EDITIONS[f"{corpus}-{edition}"]
    archive_code = code if not tag else f"{corpus}-{edition}"
    labels = ["toward", "towards", *terms] if tag and language == "en" else terms
    request = [f"{item}:{tag}" if tag else item for item in [*labels, control]]
    return dict(corpus=corpus, code=archive_code, terms=terms, start=start, end=end,
                control=control, tag=tag, labels=labels, request=request)


def series_entry(language, edition, spec, rows, source):
    return dict(language=language, corpus=spec["corpus"], edition=edition, terms=spec["terms"],
                start=spec["start"], end=spec["end"], rows=rows, source=source, denominator="unknown")


def current_entry(root, language, case):
    spec = identity(language, "current")
    corpus, terms, start, end = (spec[key] for key in ("corpus", "terms", "start", "end"))
    name = f"pair-{language}.csv"
    require((case["language"], case["corpus"], case["control"], case["terms"], case["smoothing"],
             case["year_start"], case["year_end"], case["csv"]) ==
            (language, corpus, spec["control"], terms, 0, start, end, name),
            f"Invalid current source identity for {language}")
    source = {key: case[key] for key in ("control", "request_url", "retrieved_utc", *SHA_KEYS, "csv_sha256")}
    check_source(source)
    check_request(source["request_url"], corpus, spec["request"], start, end)
    data = root / SOURCES.parent / name
    raw = data.read_bytes()
    require(sha(raw) == case["csv_sha256"], f"Changed CSV bytes for {name}")
    analyze_csv(data, start_year=start, endpoint=end, sources=root / SOURCES, pairs="none")
    reader = csv.DictReader(io.StringIO(raw.decode("utf8"), newline=""), strict=True)
    require(reader.fieldnames == ["group", "year", "variant", "frequency"], f"Wrong CSV schema for {name}")
    cells = []
    for row in reader:
        require(row["group"] == corpus, f"Wrong CSV group for {name}")
        cells.append((int(row["year"]), row["variant"], row["frequency"]))
    return series_entry(language, "current", spec, dense_rows(cells, terms, start, end), source)


def archive_path(archives, language, edition, spec):
    if edition == "current":
        return archives / "books-run-validation-0.2.1" / "snapshots" / "corpus" / spec["code"]
    if language == "en":
        return archives / "books-run-validation-0.3.0.dev1" / "versions" / spec["code"]
    return archives / "multilingual-edition-checks-20261227" / "editions" / spec["code"]


def archive_capture(folder, spec):
    verify(folder)
    raw_manifest = (folder / "manifest.json").read_bytes()
    manifest = load_json(raw_manifest)
    cfg = manifest["config"]
    fields = ("corpus", "control", "terms", "start_year", "end_year", "smoothing", "units", "families")
    expected = (spec["code"], spec["control"], spec["labels"], spec["start"], spec["end"],
                0, "fraction_by_query_order", [])
    require(tuple(cfg[field] for field in fields) == expected, f"Archive identity mismatch for {spec['code']}")
    requests = (folder / "requests.jsonl").read_bytes()
    lines = requests.splitlines()
    require(len(lines) == 1, f"Expected one batch for {spec['code']}")
    request = load_json(lines[0])
    annual = (folder / "annual.csv").read_bytes()
    require(sha(annual) == manifest["sha256"]["annual.csv"]
            and sha(requests) == manifest["sha256"]["requests.jsonl"], "Archive changed during read")
    source = dict(control=spec["control"], request_control=spec["request"][-1], request_url=request["url"],
                  retrieved_utc=request["utc"], manifest_sha256=sha(raw_manifest),
                  raw_sha256=request["sha256"], annual_sha256=sha(annual))
    check_source(source)
    check_request(source["request_url"], spec["corpus"], spec["request"], spec["start"], spec["end"])
    cells = []
    for row in csv.DictReader(io.StringIO(annual.decode("utf8"), newline=""), strict=True):
        if row["channel"] != "term" or row["key"] not in spec["terms"]:
            continue
        label = f"{row['key']}:{spec['tag']}" if spec["tag"] else row["key"]
        require((row["corpus"], row["label"], row["response_sha256"]) ==
                (spec["code"], label, source["raw_sha256"]), f"Annual identity mismatch for {spec['code']}")
        cells.append((int(row["year"]), row["key"], row["fraction"]))
    return dense_rows(cells, spec["terms"], spec["start"], spec["end"]), source


def check_historical_source(entry, spec, anchor):
    source = entry["source"]
    require(set(source) == {"control", "request_control", "request_url", "retrieved_utc", *SHA_KEYS},
            "Unexpected historical source keys")
    require((source["control"], source["request_control"]) == (spec["control"], spec["request"][-1]),
            "Historical control mismatch")
    check_source(source)
    check_request(source["request_url"], spec["corpus"], spec["request"], spec["start"], spec["end"])
    if anchor is not None:
        fields = ("tag", "start", "last", "rows", "control", "capture_utc", "request_url", *SHA_KEYS)
        expected = (spec["tag"], spec["start"], spec["end"], 2 * len(entry["rows"]),
                    source["request_control"], source["retrieved_utc"], source["request_url"],
                    *(source[key] for key in SHA_KEYS))
        require(tuple(anchor[key] for key in fields) == expected, f"Edition check mismatch for {spec['code']}")


def public_metadata(root):
    raw = (root / SOURCES).read_bytes()
    require(sha(raw) == SOURCES_SHA256, "Current source digest mismatch")
    cases = load_json(raw)["cases"]
    anchors = load_json((root / CHECKS).read_bytes())["sources"]
    expected = {f"{spec[0]}-{edition}" for language, spec in CASES.items() if language != "en"
                for edition in EDITIONS_ORDER[1:]}
    require(len(cases) == len(CASES) and {case["language"] for case in cases} == set(CASES),
            "Expected eight current source records")
    require(len(anchors) == len(expected) and {row["corpus"] for row in anchors} == expected,
            "Expected fourteen edition check records")
    current = {case["language"]: current_entry(root, case["language"], case) for case in cases}
    return current, {item["corpus"]: item for item in anchors}


def validate(payload, current, anchors):
    keys = [(language, edition) for language in CASES for edition in EDITIONS_ORDER]
    require(set(payload) == {"schema", "series"} and payload["schema"] == "language-lab/1"
            and len(payload["series"]) == len(keys), "Expected all twenty-four lab series")
    history = []
    for entry, (language, edition) in zip(payload["series"], keys, strict=True):
        spec = identity(language, edition)
        if edition == "current":
            require(entry == current[language], f"Current lab series differs from the bound CSV for {language}")
            continue
        rows = entry["rows"]
        cells = ((year, term, text) for year, *values in rows
                 for term, text in zip(spec["terms"], values, strict=True))
        checked = dense_rows(cells, spec["terms"], spec["start"], spec["end"])
        require(entry == series_entry(language, edition, spec, checked, entry["source"]),
                f"Unexpected historical series for {language} {edition}")
        check_historical_source(entry, spec, anchors.get(spec["code"]))
        history.append(entry)
    pin = sha(render(history))
    require(pin == HISTORY_SHA256, "Historical lab projection digest mismatch")
    return pin


def replay(archives, current):
    series = []
    for language in CASES:
        for edition in EDITIONS_ORDER:
            spec = identity(language, edition)
            this = archive_path(archives, language, edition, spec)
            rows, source = archive_capture(this, spec)
            if edition == "current":
                expected = current[language]
                require(rows == expected["rows"]
                        and all(source[key] == expected["source"][key] for key in source if key != "request_control"),
                        f"Current archive and public CSV differ for {language}")
                series.append(expected)
            else:
                series.append(series_entry(language, edition, spec, rows, source))
    return dict(schema="language-lab/1", series=series)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="books-run root for full archive replay")
    parser.add_argument("--check", action="store_true", help="Verify without rewriting the public data")
    args = parser.parse_args(argv)
    if not args.check and args.archives is None:
        parser.error("Pass --archives to build, or --check to verify the public data offline")
    current, anchors = public_metadata(ROOT)
    target = ROOT / OUTPUT
    payload = decode(target.read_bytes()) if args.archives is None else replay(args.archives, current)
    historical_pin = validate(payload, current, anchors)
    expected = render(payload)
    if args.check:
        require(target.read_bytes() == expected, "Public lab data differs from full replay")
    else:
        target.write_bytes(expected)
    print(f"Verified {len(payload['series'])} series and {sum(len(item['rows']) for item in payload['series'])} years; "
          f"historical projection {historical_pin}")


if __name__ == "__main__":
    main()
