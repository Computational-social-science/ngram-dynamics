"""Capture and verify five frozen Viewer spelling comparisons."""

import argparse
import csv
import io
import json
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

from usage_frequency.transport import Transport
from usage_frequency.viewer import check_request as check_metadata, decode

from build_language_lab import check_request, dense_rows, load_json, require, sha
from build_topics import FIRST, JS_PATH as TOPICS_JS, JS_SHA256 as TOPICS_SHA256, LAST, LEDGER
from build_topics import LITERAL_REPLAY, PREFIX as TOPICS_PREFIX, panel_archive, read_ledger

LAB = TOPICS_JS.parent
JS_PATH = LAB / "topic-variants-data.js"
CSV_PATH = LAB / "data" / "topic-variants.csv"
PREFIX = b"window.NGRAM_TOPIC_VARIANTS = "
JS_SHA256 = "fad4a77132a1a1b44e669ea8db8b620178790ce84c9cab819e0a7a70537ada84"
CSV_SHA256 = "05cd4825c6dd348a9365c39ef0bf9232c1e26e4a33ec2833fb241440175532f6"
CASES = (
    ("ru-e", "colors", "ru", {"зелёный": "зеленый", "жёлтый": "желтый"}, None),
    ("zh-space", "politics", "zh-CN", {"独裁制": "独裁 制"}, None),
    ("he-space", "society", "he", {"בית־ספר": "בית ספר"}, None),
    ("he-ascii", "society", "he", {"בית־ספר": "בית-ספר"}, "[בית-ספר]"),
    ("he-tokens", "society", "he", {"בית־ספר": "בית - ספר"}, "[בית - ספר]"),
)


def specifications(ledger):
    base = {(p["theme"], p["language"]): p for p in ledger}
    for variant, theme, language, replacements, expression in CASES:
        baseline = base[theme, language]
        terms = [replacements.get(t, t) for t in baseline["terms"]]
        require(replacements.keys() <= set(baseline["terms"]) and len(set(terms)) == 4, "Invalid frozen variant")
        changed = set(replacements.values())
        request = [expression if expression and t in changed else t for t in terms]
        request.append(baseline["control"])
        alternates = set(replacements) | LITERAL_REPLAY[(theme, baseline["corpus"])]
        if language == "he":
            alternates |= {"בית - ספר", "[בית-ספר]", "[בית - ספר]"}
        yield dict(variant=variant, baseline=baseline, terms=terms, request=request,
                   excluded=sorted(alternates - set(terms)), unchanged=[t for t in terms if t not in changed])


def records(raw, labels):
    # Enforce the provider schema and validate numeric values before extracting their lexical spelling.
    decode(raw, labels, FIRST, LAST, exact=True)
    return {item["ngram"]: item["timeseries"] for item in json.loads(raw, parse_float=str, parse_int=str)}


def output_identity(spec):
    base = spec["baseline"]
    return dict(variant=spec["variant"], theme=base["theme"], language=base["language"], corpus=base["corpus"],
                edition="current", terms=spec["terms"])


def query_url(spec):
    query = urlencode(dict(content=",".join(spec["request"]), year_start=FIRST, year_end=LAST,
                           corpus=spec["baseline"]["corpus"], smoothing=0))
    return "https://books.google.com/ngrams/json?" + query


def project(raw, spec, original, raw_sha256):
    base = spec["baseline"]
    control = base["control"]
    values = records(raw, [*spec["terms"], control, *spec["excluded"]])
    require(all(control in observed and all(Decimal(x) > 0 for x in observed[control])
                for observed in (original, values)), "Missing or nonpositive positive control")
    for term in [*spec["unchanged"], control]:
        before, after = original.get(term), values.get(term)
        require((before is None and after is None) or
                (before is not None and after is not None and
                 all(Decimal(a) == Decimal(b) for a, b in zip(before, after, strict=True))),
                f"Baseline comparison differs for {term!r}")
    prior_excluded = sorted(set(original) & LITERAL_REPLAY[(base["theme"], base["corpus"])])
    overlap = []
    for label in prior_excluded:
        later = values.get(label)
        differences = None if later is None else [
            FIRST + k for k, (a, b) in enumerate(zip(original[label], later, strict=True)) if Decimal(a) != Decimal(b)]
        overlap.append(dict(label=label, changed_years=differences))
    rows = [[year, *(values[t][i] if t in values else None for t in spec["terms"])]
            for i, year in enumerate(range(FIRST, LAST + 1))]
    comparison = dict(sha256=raw_sha256, unchanged_terms=spec["unchanged"], excluded_overlap=overlap)
    return rows, sorted(values.keys() & set(spec["excluded"])), comparison


def read_baseline(path, specs):
    raw = TOPICS_JS.read_bytes()
    require(sha(raw) == TOPICS_SHA256, "Frozen topic projection mismatches")
    published = load_json(raw[len(TOPICS_PREFIX):-2])["series"]
    trusted = {(p["theme"], p["corpus"]): p for p in published}
    witnesses = {}
    for spec in specs:
        base = spec["baseline"]
        key = base["theme"], base["corpus"]
        if key in witnesses:
            continue
        folder = path / key[0] / key[1]
        trusted_panel = trusted[key]
        rows, source = panel_archive(folder, base)
        require(rows == trusted_panel["rows"] and source == trusted_panel["source"], "Baseline archive mismatches")
        raw = (folder / "response.json").read_bytes()
        require(sha(raw) == source["sha256"], "Baseline response digest mismatch")
        values = records(raw, [*base["request"], *sorted(LITERAL_REPLAY[key])])
        witnesses[key] = values, source["sha256"]
    return witnesses


def witness(spec, witnesses):
    return witnesses[spec["baseline"]["theme"], spec["baseline"]["corpus"]]


def render_js(payload):
    return PREFIX + json.dumps(payload, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf8") + b";\n"


def render_csv(payload):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("group", "year", "variant", "frequency"))
    for item in payload["series"]:
        group = "/".join(item[key] for key in ("corpus", "theme", "variant"))
        for year, *values in item["rows"]:
            writer.writerows((group, year, term, value) for term, value in zip(item["terms"], values, strict=True))
    return stream.getvalue().encode("utf8")


def capture(path, specs, witnesses):
    client = Transport(path / "_cache", refresh=True, delay=2.1, retries=2, timeout=25)
    for spec in specs:
        folder = path / spec["variant"]
        if folder.exists():
            continue
        # Preserve even a response that fails semantic validation for inspection. Never retry it as an alias.
        raw, request = client.get(query_url(spec))
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "response.json").write_bytes(raw)
        (folder / "request.json").write_bytes((json.dumps(request, sort_keys=True) + "\n").encode("utf8"))
        project(raw, spec, *witness(spec, witnesses))
        print(f"{spec['variant']} verified", flush=True)


def replay(path, specs, witnesses):
    series = []
    for spec in specs:
        folder = path / spec["variant"]
        record = load_json((folder / "request.json").read_bytes())
        check_metadata(record)
        check_request(record["url"], spec["baseline"]["corpus"], spec["request"], FIRST, LAST)
        raw = (folder / "response.json").read_bytes()
        require(sha(raw) == record["sha256"], "Variant response digest mismatch")
        rows, excluded, comparison = project(raw, spec, *witness(spec, witnesses))
        source = dict(url=record["url"], sha256=record["sha256"], retrieved_utc=record["utc"],
                      control=spec["baseline"]["control"], baseline_comparison=comparison)
        if excluded:
            source["excluded_response_labels"] = excluded
        series.append(dict(output_identity(spec), rows=rows, source=source))
    return dict(series=series)


def verify_public(payload, specs):
    require(set(payload) == {"series"} and len(payload["series"]) == len(specs), "Incomplete variant projection")
    for panel, spec in zip(payload["series"], specs, strict=True):
        require({k: v for k, v in panel.items() if k not in ("rows", "source")} == output_identity(spec),
                "Wrong variant panel")
        src = panel["source"]
        check_request(src["url"], panel["corpus"], spec["request"], FIRST, LAST)
        control = spec["baseline"]["control"]
        require(control == src["control"], "Wrong variant positive control")
        comparison = src["baseline_comparison"]
        require(comparison["unchanged_terms"] == spec["unchanged"], "Wrong baseline overlap")
        for digest in (src["sha256"], comparison["sha256"]):
            require(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "Wrong response digest")
        require(set(src.get("excluded_response_labels", [])) <= set(spec["excluded"]), "Wrong excluded label")
        rows = panel["rows"]
        cells = ((y, term, value) for y, *values in rows for term, value in zip(spec["terms"], values, strict=True))
        require(rows == dense_rows(cells, spec["terms"], FIRST, LAST), "Noncanonical variant rows")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Private variant archive root")
    parser.add_argument("--baseline", type=Path, help="Verified topics-v1 archive root")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--fetch", action="store_true")
    action.add_argument("--project", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if bool(args.archives) != bool(args.baseline) or (args.fetch or args.project) and args.archives is None:
        parser.error("Supply --archives and --baseline together for fetch, projection or archive replay")
    specs = list(specifications(read_ledger(LEDGER)))
    if args.archives is not None:
        base = read_baseline(args.baseline, specs)
        if args.fetch:
            capture(args.archives, specs, base)
        payload = replay(args.archives, specs, base)
        if args.fetch:
            return
    else:
        raw = JS_PATH.read_bytes()
        require(raw.startswith(PREFIX) and raw.endswith(b";\n"), "Invalid variant JS wrapper")
        payload = load_json(raw[len(PREFIX):-2])
    verify_public(payload, specs)
    js, csv_bytes = render_js(payload), render_csv(payload)
    if args.check:
        require(sha(js) == JS_SHA256 and sha(csv_bytes) == CSV_SHA256, "Variant projection digest mismatch")
        require(JS_PATH.read_bytes() == js and CSV_PATH.read_bytes() == csv_bytes, "Noncanonical public variants")
    else:
        require(JS_SHA256 in (None, sha(js)) and CSV_SHA256 in (None, sha(csv_bytes)), "Variant pins need review")
        JS_PATH.write_bytes(js)
        CSV_PATH.write_bytes(csv_bytes)
    print(f"Verified {len(specs)} variants, {len(specs) * (LAST - FIRST + 1)} annual rows")
    print(f"JS SHA-256 {sha(js)}; CSV SHA-256 {sha(csv_bytes)}")


if __name__ == "__main__":
    main()
