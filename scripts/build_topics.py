"""Capture and verify the registered multilingual topic panels in Google Books."""

import argparse
import csv
import io
import json
import unicodedata
from pathlib import Path
from urllib.parse import urlencode

from ngram_dynamics import fetch, language_profile
from usage_frequency.transport import Transport
from usage_frequency.viewer import decode as decode_viewer, check_request as check_metadata

from build_language_lab import CASES, archive_capture, check_request, check_source, dense_rows, load_json, require, sha
from build_seasons import SOURCE_KEYS

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "docs" / "topic-review.csv"
LAB = ROOT / "docs" / "i18n"
JS_PATH = LAB / "topics-data.js"
CSV_PATH = LAB / "data" / "topics.csv"
PREFIX = b"window.NGRAM_TOPICS = "
FIRST, LAST = 1970, 2022
THEMES = ("colors", "emotions", "technology", "politics", "society")
FIELDS = ("theme", "language", "corpus", "first", "second", "third", "fourth")
ROSTER_SHA256 = "afd6e68af42545f9574cb4437d8852fa231c4a3da7085cd7525dcaba0be8f1c9"
# Viewer sometimes changes the spelling of these frozen queries. A known
# unexpected label is excluded and recorded. It never becomes a roster term.
LITERAL_REPLAY = {
    ("politics", "zh"): {"独裁 制"},
    ("colors", "ru"): {"\u0437\u0435\u043b\u0435\u043d\u044b\u0439", "\u0436\u0435\u043b\u0442\u044b\u0439"},
    ("society", "iw"): {"\u05d1\u05d9\u05ea \u05e1\u05e4\u05e8", "\u05d1\u05d9\u05ea-\u05e1\u05e4\u05e8"},
}
JS_SHA256 = "215527eefd0aa6eb01ab9e9b680f40e15a07c0acb4a2069056e4fd36182082be"
CSV_SHA256 = "ebcb6ceca7340b5fc39a813c89ed728ed3882744204c005002a8ba72b13ac2d7"


def read_ledger(path):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf8"), newline=""))
    require(tuple((reader.fieldnames or [])[:7]) == FIELDS and
            len(set(reader.fieldnames)) == len(reader.fieldnames), "Unexpected topic ledger columns")
    rows = list(reader)
    # Only the frozen queries define this projection. Annotations are optional.
    roster = [[row[key] for key in FIELDS] for row in rows]
    witness = json.dumps(roster, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    require(sha(witness) == ROSTER_SHA256, "Topic roster digest mismatch")
    expected = [(theme, language) for theme in THEMES for language in CASES]
    keys = [(row["theme"], row["language"]) for row in rows]
    require(len(keys) == len(expected) and set(keys) == set(expected), "Expected 40 unique topic panels")
    return [topic_spec(row) for row in rows]


def topic_spec(row):
    language = row["language"]
    corpus, control, *_ = CASES[language]
    terms = [row[key] for key in FIELDS[3:7]]
    require(corpus == row["corpus"] and control not in terms, "Incorrect topic corpus or control")
    require(len({unicodedata.normalize("NFC", t) for t in terms}) == 4
            and all(t and not any(c.isspace() or c in ",:" for c in t) for t in terms),
            "Expected four distinct literal terms")
    return dict(theme=row["theme"], language=language, corpus=corpus, code=corpus, tag="", control=control,
                start=FIRST, end=LAST, terms=terms, labels=terms, request=[*terms, control])


def render_js(payload):
    return PREFIX + json.dumps(payload, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf8") + b";\n"


def render_csv(payload):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("group", "year", "variant", "frequency"))
    for item in payload["series"]:
        group = f"{item['corpus']}/{item['theme']}"
        for year, *values in item["rows"]:
            writer.writerows((group, year, term, text) for term, text in zip(item["terms"], values, strict=True))
    return stream.getvalue().encode("utf8")


def identity(spec):
    return {k: spec[k] for k in ("theme", "language", "corpus", "terms")} | {"edition": "current"}


def validate_panel(item, spec):
    observed = {k: v for k, v in item.items() if k not in ("rows", "source")}
    require(observed == identity(spec), "Topic panel identity or unregistered terms")
    source = item["source"]
    control = spec["control"]
    extra = set(source) - set(SOURCE_KEYS)
    require(extra <= {"excluded_response_labels"} and set(SOURCE_KEYS) <= set(source)
            and source["control"] == source["request_control"] == control,
            "Incorrect topic control")
    excluded = source.get("excluded_response_labels", [])
    allow = LITERAL_REPLAY.get((spec["theme"], spec["corpus"]), set())
    require(isinstance(excluded, list) and sorted(set(excluded)) == excluded and set(excluded) <= allow,
            "Unexpected excluded response labels")
    check_source(dict(source, raw_sha256=source["sha256"]))
    check_request(source["url"], spec["corpus"], spec["request"], FIRST, LAST)
    rows = item["rows"]
    cells = ((year, term, text) for year, *values in rows
             for term, text in zip(spec["terms"], values, strict=True))
    require(dense_rows(cells, spec["terms"], FIRST, LAST) == rows, "Noncanonical topic row grid")


def validate(payload, specs):
    require(set(payload) == {"series"} and len(payload["series"]) == len(specs), "Incomplete topic projection")
    for item, spec in zip(payload["series"], specs, strict=True):
        validate_panel(item, spec)


def archive_folder(archives, spec):
    return archives / spec["theme"] / spec["corpus"]


def literal_values(raw, spec):
    permitted = LITERAL_REPLAY[(spec["theme"], spec["corpus"])]
    values = decode_viewer(raw, [*spec["request"], *sorted(permitted)], FIRST, LAST)
    control = spec["control"]
    require(control in values and any(float(value) > 0 for value in values[control]),
            "Missing or flat positive control")
    excluded = sorted(values.keys() & permitted)
    rows = [[y, *(str(values[t][i]) if t in values else None for t in spec["terms"])]
            for i, y in enumerate(range(FIRST, LAST + 1))]
    return rows, excluded


def literal_url(spec):
    query = urlencode(dict(content=",".join(spec["request"]), year_start=FIRST, year_end=LAST,
                           corpus=spec["corpus"], smoothing=0))
    return "https://books.google.com/ngrams/json?" + query


def literal_capture(folder, spec, client):
    url = literal_url(spec)
    raw, record = client.get(url, validate=lambda blob: literal_values(blob, spec))
    rows, _ = literal_values(raw, spec)
    annual = render_csv({"series": [dict(identity(spec), rows=rows)]})
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "response.json").write_bytes(raw)
    (folder / "annual.csv").write_bytes(annual)
    (folder / "manifest.json").write_bytes((json.dumps({"format": "topic-literal-v1", "request": record,
                                                         "annual_sha256": sha(annual)},
                                                        ensure_ascii=False, sort_keys=True) + "\n").encode("utf8"))


def panel_archive(folder, spec):
    if (spec["theme"], spec["corpus"]) not in LITERAL_REPLAY:
        rows, evidence = archive_capture(folder, spec)
        return rows, dict(url=evidence.pop("request_url"), sha256=evidence.pop("raw_sha256"), **evidence)
    raw_manifest = (folder / "manifest.json").read_bytes()
    manifest = load_json(raw_manifest)
    require(manifest["format"] == "topic-literal-v1", "Incorrect literal archive format")
    record = manifest["request"]
    check_metadata(record)
    check_request(record["url"], spec["corpus"], spec["request"], FIRST, LAST)
    raw = (folder / "response.json").read_bytes()
    require(sha(raw) == record["sha256"], "Literal response digest mismatch")
    rows, excluded = literal_values(raw, spec)
    annual = (folder / "annual.csv").read_bytes()
    require(annual == render_csv({"series": [dict(identity(spec), rows=rows)]})
            and sha(annual) == manifest["annual_sha256"], "Literal annual projection differs")
    source = dict(url=record["url"], sha256=record["sha256"], manifest_sha256=sha(raw_manifest),
                  annual_sha256=sha(annual), retrieved_utc=record["utc"], control=spec["control"],
                  request_control=spec["control"])
    if excluded:
        source["excluded_response_labels"] = excluded
    return rows, source


def replay(archives, specs):
    output = []
    for spec in specs:
        rows, source = panel_archive(archive_folder(archives, spec), spec)
        output.append(dict(identity(spec), rows=rows, source=source))
    return dict(series=output)


def capture(archives, specs):
    client = Transport(archives / "_cache", refresh=True, delay=2.1, retries=2, timeout=25)
    for index, spec in enumerate(specs, 1):
        folder = archive_folder(archives, spec)
        if not folder.exists():
            folder.parent.mkdir(parents=True, exist_ok=True)
            if (spec["theme"], spec["corpus"]) in LITERAL_REPLAY:
                literal_capture(folder, spec, client)
            else:
                fetch(folder, terms=spec["terms"], start_year=FIRST, end_year=LAST, corpus=spec["corpus"],
                      control=spec["control"], profile=language_profile(spec["corpus"]), transport=client)
        panel_archive(folder, spec)
        print(f"{index}/{len(specs)} {spec['theme']}/{spec['corpus']} verified", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Private topic archive root")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--fetch", action="store_true", help="Acquire missing captures and verify locally")
    action.add_argument("--check", action="store_true", help="Check the frozen public files")
    action.add_argument("--project", action="store_true", help="Build public files from verified captures")
    args = parser.parse_args(argv)
    if (args.fetch or args.project) and args.archives is None:
        parser.error("--fetch and --project require --archives")
    specs = read_ledger(LEDGER)
    if args.fetch:
        capture(args.archives, specs)
        return
    if args.archives is None:
        raw = JS_PATH.read_bytes()
        require(raw.startswith(PREFIX) and raw.endswith(b";\n"), "Invalid topics data wrapper")
        payload = load_json(raw[len(PREFIX):-2])
    else:
        payload = replay(args.archives, specs)
    validate(payload, specs)
    js, csv_bytes = render_js(payload), render_csv(payload)
    if args.check:
        require(JS_SHA256 == sha(js) and CSV_SHA256 == sha(csv_bytes), "Topic projection digest mismatch")
        require(JS_PATH.read_bytes() == js and CSV_PATH.read_bytes() == csv_bytes, "Topic projection bytes differ")
    else:
        require(JS_SHA256 in (None, sha(js)) and CSV_SHA256 in (None, sha(csv_bytes)), "Topic pins need review")
        JS_PATH.write_bytes(js)
        CSV_PATH.write_bytes(csv_bytes)
    print(f"Verified {len(specs)} topic panels, {len(specs) * (LAST - FIRST + 1)} annual rows")
    print(f"JS SHA-256 {sha(js)}; CSV SHA-256 {sha(csv_bytes)}")


if __name__ == "__main__":
    main()
