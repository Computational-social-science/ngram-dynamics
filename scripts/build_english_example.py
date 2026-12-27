"""Replay or verify exact four-query English Viewer fractions offline."""

import argparse
import csv
import io
import json
from pathlib import Path

from build_language_lab import (archive_capture, check_request, check_source, dense_rows,
                                load_json, require, sha)


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "docs/i18n"
JS_PATH = LAB / "english-four.js"
CSV_PATH = LAB / "data/english-four.csv"
PREFIX = b"window.NGRAM_ENGLISH = "
TERMS = ["toward", "towards", "color", "colour"]
CORPORA = ("en", "en-US", "en-GB")
FIRST, PRIOR_FIRST, LAST = 1800, 1900, 2022
SOURCE_KEYS = ("control", "request_control", "request_url", "retrieved_utc",
               "manifest_sha256", "raw_sha256", "annual_sha256")
FIELDNAMES = ("group", "year", "variant", "frequency")
JS_SHA256 = "de2429033680d81a2d7b6d6ed4a8143a32a611aab15b0a6e5d9dff79f680d6e3"
CSV_SHA256 = "50125b735f279972dc0dd455696d323a387a5d7375ec3d04f9c1b8625137aaa0"


def spec(corpus, start):
    return dict(corpus=corpus, code=corpus, terms=TERMS, labels=TERMS,
                control="the", tag="", request=[*TERMS, "the"], start=start, end=LAST)


def check_overlap(fresh, prior, corpus):
    indexed = {row[0]: row[1:] for row in fresh}
    for year, *values in prior:
        require(indexed.get(year) == values, f"Exact overlap mismatch for {corpus} in {year}")


def replay(archives):
    series = []
    for corpus in CORPORA:
        directory = "english-four" if corpus == "en" else f"english-four-{corpus}"
        capture = archives / "language-lab-20261227" / directory
        predecessor = archives / "books-run-validation-0.2.1" / "snapshots" / "english" / corpus
        rows, source = archive_capture(capture, spec(corpus, FIRST))
        prior_rows, prior_source = archive_capture(predecessor, spec(corpus, PRIOR_FIRST))
        check_overlap(rows, prior_rows, corpus)
        source.update({f"prior_{key}": value for key, value in prior_source.items()})
        series.append(dict(corpus=corpus, start=FIRST, end=LAST, rows=rows,
                           source=source, denominator="unknown"))
    return dict(schema="english-four/1", terms=TERMS, series=series)


def render_js(payload):
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return PREFIX + body.encode("utf8") + b";\n"


def render_csv(payload):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDNAMES)
    for record in payload["series"]:
        for year, *values in record["rows"]:
            writer.writerows((record["corpus"], year, term, value)
                             for term, value in zip(TERMS, values, strict=True))
    return stream.getvalue().encode("utf8")


def decode(raw):
    require(raw.startswith(PREFIX) and raw.endswith(b";\n"), "Invalid English example wrapper")
    require(JS_SHA256 is not None and sha(raw) == JS_SHA256, "English example projection digest mismatch")
    payload = load_json(raw[len(PREFIX):-2])
    require(render_js(payload) == raw, "Noncanonical English projection")
    return payload


def check_source_pair(source, corpus):
    require(set(source) == set(SOURCE_KEYS) | {f"prior_{key}" for key in SOURCE_KEYS},
            f"Unexpected source fields for {corpus}")
    for prefix, start in (("", FIRST), ("prior_", PRIOR_FIRST)):
        witness = {key: source[prefix + key] for key in SOURCE_KEYS}
        require(witness["control"] == witness["request_control"] == "the",
                f"Positive control mismatch for {corpus}")
        check_source(witness)
        check_request(witness["request_url"], corpus, [*TERMS, "the"], start, LAST)


def validate(payload):
    require(set(payload) == {"schema", "terms", "series"} and payload["schema"] == "english-four/1"
            and payload["terms"] == TERMS and len(payload["series"]) == len(CORPORA),
            "Expected three English collections and four exact query terms")
    for record, corpus in zip(payload["series"], CORPORA, strict=True):
        require(set(record) == {"corpus", "start", "end", "rows", "source", "denominator"}
                and (record["corpus"], record["start"], record["end"], record["denominator"]) ==
                (corpus, FIRST, LAST, "unknown"), f"Incorrect English projection identity for {corpus}")
        rows = record["rows"]
        cells = ((year, term, value) for year, *values in rows for term, value in zip(TERMS, values, strict=True))
        require(dense_rows(cells, TERMS, FIRST, LAST) == rows, f"Unordered or noncanonical years for {corpus}")
        check_source_pair(record["source"], corpus)


def check_existing_csv(path, groups, series, *, outside=()):
    expected = {(name, year, term) for name, (_, terms) in groups.items()
                for year in range(PRIOR_FIRST, LAST + 1) for term in terms}
    seen = set()
    with path.open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        require(tuple(reader.fieldnames or ()) == FIELDNAMES, f"Wrong CSV header in {path.name}")
        for row in reader:
            name, year, term = row["group"], int(row["year"]), row["variant"]
            if name in outside:
                continue
            key = name, year, term
            require(key in expected and key not in seen, f"Unexpected or duplicate cell in {path.name}: {key!r}")
            seen.add(key)
            corpus, _ = groups[name]
            value = series[corpus][year][TERMS.index(term)]
            require((row["frequency"] or None) == value, f"Exact overlap mismatch in {path.name}: {key!r}")
    require(seen == expected, f"Missing overlap cells in {path.name}")
    return len(seen)


def check_existing(payload, data_dir):
    project = {item["corpus"]: {year: values for year, *values in item["rows"]} for item in payload["series"]}
    separate = {f"{code}/color": (code, TERMS[2:]) for code in CORPORA if code != "en"}
    separate.update({f"{code}/toward": (code, TERMS[:2]) for code in CORPORA})
    return check_existing_csv(data_dir / "english-collections.csv", separate, project, outside=("en-fiction/color",)) + (
        check_existing_csv(data_dir / "pair-en.csv", {"en": ("en", TERMS[2:])}, project)
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Books Run root for both capture sets")
    parser.add_argument("--check", action="store_true", help="Validate without writing")
    args = parser.parse_args(argv)
    if args.archives is None and not args.check:
        parser.error("Pass --archives to build, or --check to validate public evidence")
    payload = decode(JS_PATH.read_bytes()) if args.archives is None else replay(args.archives)
    validate(payload)
    checked = check_existing(payload, LAB / "data")
    js, csv_text = render_js(payload), render_csv(payload)
    require(JS_SHA256 in (None, sha(js)), "English example projection digest mismatch")
    require(CSV_SHA256 in (None, sha(csv_text)), "English example CSV digest mismatch")
    if args.check:
        require(JS_PATH.read_bytes() == js and CSV_PATH.read_bytes() == csv_text,
                "Public English data differs from canonical replay")
    else:
        JS_PATH.write_bytes(js)
        CSV_PATH.write_bytes(csv_text)
    annual = sum(len(item["rows"]) for item in payload["series"])
    print(f"Verified {len(CORPORA)} collections, {annual} four-term years, {checked} pinned public overlap cells")
    print(f"JS SHA-256 {sha(js)}; CSV SHA-256 {sha(csv_text)}")


if __name__ == "__main__":
    main()
