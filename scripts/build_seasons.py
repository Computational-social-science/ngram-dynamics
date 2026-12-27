"""Capture, project and verify fixed four-season Google Books Viewer queries."""

import argparse
import csv
import io
import json
from pathlib import Path

from ngram_dynamics import fetch, language_profile
from usage_frequency.profiles import EDITIONS
from usage_frequency.transport import Transport

from build_language_lab import CASES, archive_capture, check_request, check_source, dense_rows, load_json, require, sha


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "docs" / "i18n"
JS_PATH = LAB / "seasons-data.js"
CSV_PATH = LAB / "data" / "seasons.csv"
PREFIX = b"window.NGRAM_SEASONS = "
FIRST = 1970
EDITIONS_ORDER = ("current", "2019", "2012")
SOURCE_KEYS = ("url", "sha256", "manifest_sha256", "annual_sha256", "retrieved_utc", "control", "request_control")
TERMS = {
    "en": ["spring", "summer", "autumn", "winter"],
    "zh-CN": ["\u6625\u5929", "\u590f\u5929", "\u79cb\u5929", "\u51ac\u5929"],
    "fr": ["printemps", "\u00e9t\u00e9", "automne", "hiver"],
    "de": ["Fr\u00fchling", "Sommer", "Herbst", "Winter"],
    "es": ["primavera", "verano", "oto\u00f1o", "invierno"],
    "it": ["primavera", "estate", "autunno", "inverno"],
    "ru": ["\u0432\u0435\u0441\u043d\u0430", "\u043b\u0435\u0442\u043e", "\u043e\u0441\u0435\u043d\u044c", "\u0437\u0438\u043c\u0430"],
    "he": ["\u05d0\u05d1\u05d9\u05d1", "\u05e7\u05d9\u05e5", "\u05e1\u05ea\u05d9\u05d5", "\u05d7\u05d5\u05e8\u05e3"],
}
JS_SHA256 = "7291aa6bd0747cb28e8dcf03de97a2675d888a54398f1f3d4876436bb04af924"
CSV_SHA256 = "6cf7457ccb4900683bfa7bbe402f433aad0cb082e78eb0bd88cc71a68f7b1d1d"


def season_spec(language, edition):
    corpus, control, *_ = CASES[language]
    code = corpus if edition == "current" else f"{corpus}-{edition}"
    _, tag, end = EDITIONS[code] if edition != "current" else (corpus, "", 2022)
    terms = TERMS[language]
    request = [f"{term}:{tag}" if tag else term for term in [*terms, control]]
    return dict(corpus=corpus, code=code, start=FIRST, end=end, terms=terms, labels=terms,
                control=control, tag=tag, request=request)


def render_js(payload):
    return PREFIX + json.dumps(payload, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf8") + b";\n"


def decode(raw):
    require(raw.startswith(PREFIX) and raw.endswith(b";\n"), "Invalid seasons data wrapper")
    require(JS_SHA256 is not None and sha(raw) == JS_SHA256, "Seasons historical projection digest mismatch")
    payload = load_json(raw[len(PREFIX):-2])
    require(render_js(payload) == raw, "Noncanonical seasons data bytes")
    return payload


def render_csv(payload):
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("group", "year", "variant", "frequency"))
    for item in payload["series"]:
        group = f"{item['corpus']}/{item['edition']}"
        for year, *values in item["rows"]:
            writer.writerows((group, year, term, text) for term, text in zip(item["terms"], values, strict=True))
    return output.getvalue().encode("utf8")


def check_identity(item, language, edition, spec):
    require(set(item) == {"language", "corpus", "edition", "terms", "rows", "source"}
            and (item["language"], item["corpus"], item["edition"], item["terms"]) ==
            (language, spec["corpus"], edition, spec["terms"]), f"Incorrect seasonal pair identity for {language}")
    source = item["source"]
    require(set(source) == set(SOURCE_KEYS)
            and (source["control"], source["request_control"]) == (spec["control"], spec["request"][-1]),
            f"Unexpected source identity for {language} {edition}")
    check_source(dict(source, raw_sha256=source["sha256"]))
    check_request(source["url"], spec["corpus"], spec["request"], FIRST, spec["end"])


def validate(payload):
    keys = [(language, edition) for language in TERMS for edition in EDITIONS_ORDER]
    require(set(payload) == {"series"} and len(payload["series"]) == len(keys), "Expected twenty-four season series")
    for item, (language, edition) in zip(payload["series"], keys, strict=True):
        spec = season_spec(language, edition)
        check_identity(item, language, edition, spec)
        rows = item["rows"]
        cells = ((year, term, text) for year, *values in rows
                 for term, text in zip(spec["terms"], values, strict=True))
        require(dense_rows(cells, spec["terms"], FIRST, spec["end"]) == rows,
                f"Invalid or reordered annual rows for {language} {edition}")


def replay(archives):
    output = []
    for language in TERMS:
        for edition in EDITIONS_ORDER:
            spec = season_spec(language, edition)
            rows, evidence = archive_capture(archives / spec["code"], spec)
            source = dict(url=evidence.pop("request_url"), sha256=evidence.pop("raw_sha256"), **evidence)
            output.append(dict(language=language, corpus=spec["corpus"], edition=edition,
                               terms=spec["terms"], rows=rows, source=source))
    return dict(series=output)


def capture(archives):
    client = Transport(archives / "_cache", refresh=True, delay=2.1, retries=2, timeout=25)
    for language in TERMS:
        for edition in EDITIONS_ORDER:
            spec = season_spec(language, edition)
            folder = archives / spec["code"]
            if not folder.exists():
                fetch(folder, terms=spec["terms"], start_year=FIRST, end_year=spec["end"], corpus=spec["code"],
                      control=spec["control"], profile=language_profile(spec["code"]), transport=client)
            print(f"Local capture {spec['code']} {FIRST}–{spec['end']}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Seasonal private archive root")
    parser.add_argument("--check", action="store_true", help="Verify without writing")
    parser.add_argument("--fetch", action="store_true", help="Acquire only missing captures before replay")
    args = parser.parse_args(argv)
    if (args.archives is None and (not args.check or args.fetch)) or (args.check and args.fetch):
        parser.error("Use --check, --archives, or --archives with --fetch")
    if args.fetch:
        capture(args.archives)
    payload = decode(JS_PATH.read_bytes()) if args.archives is None else replay(args.archives)
    validate(payload)
    js, csv_data = render_js(payload), render_csv(payload)
    require(JS_SHA256 in (None, sha(js)) and CSV_SHA256 in (None, sha(csv_data)),
            "Seasons replay disagrees with the public pins")
    if args.check:
        require(JS_PATH.read_bytes() == js and CSV_PATH.read_bytes() == csv_data,
                "Public seasons data differs from replay")
    else:
        JS_PATH.write_bytes(js)
        CSV_PATH.write_bytes(csv_data)
    print(f"Verified {len(payload['series'])} series and {sum(len(item['rows']) for item in payload['series'])} years")
    print(f"JS SHA-256 {sha(js)}; CSV SHA-256 {sha(csv_data)}")


if __name__ == "__main__":
    main()
