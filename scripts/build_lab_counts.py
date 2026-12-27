"""Project exact Google Books v3 one-gram counts from pinned local files."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from ngram_dynamics import analyze_v3

from build_language_lab import CASES, load_json, require, sha

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/i18n/lab-counts.js"
SOURCE_DIR = ROOT / "docs/i18n/counts"
PREFIX = b"window.NGRAM_LAB_COUNTS = "
RELEASE = "20200217"
LAST = 2019
COUNTS_SHA256 = "9c0516049bdfa13a82585f8a8fa5e1d5886e8c4736e5c3519f42ff63d036c994"
BASE = f"https://storage.googleapis.com/books/ngrams/books/{RELEASE}/"
SHARDS = {
    "en": ("eng", "1-00017-of-00024.gz"),
    "zh": ("chi_sim", "1-00000-of-00001.gz"),
    "fr": ("fre", "1-00003-of-00006.gz"),
    "de": ("ger", "1-00004-of-00008.gz"),
    "es": ("spa", "1-00002-of-00003.gz"),
    "it": ("ita", "1-00001-of-00002.gz"),
    "ru": ("rus", "1-00001-of-00002.gz"),
    "iw": ("heb", "1-00000-of-00001.gz"),
}
DIGESTS = {"sha256": 64, "md5": 32, "total_sha256": 64, "total_md5": 32, "index_sha256": 64}
INTEGER = re.compile(r"0|[1-9][0-9]*")


def render(payload):
    return PREFIX + json.dumps(payload, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf8") + b";\n"


def decode(raw):
    require(raw.startswith(PREFIX) and raw.endswith(b";\n"), "Invalid lab counts wrapper")
    require(COUNTS_SHA256 is not None and sha(raw) == COUNTS_SHA256, "Public count projection digest mismatch")
    payload = load_json(raw[len(PREFIX):-2])
    require(render(payload) == raw, "Noncanonical public count bytes")
    return payload


def manifest_entry(raw, corpus):
    document = load_json(raw)
    require(isinstance(document, list) and len(document) == 1 and isinstance(document[0], dict),
            "Expected one v3 shard record")
    entry, = document
    tag, name = SHARDS[corpus]
    base = BASE + tag + "/"
    identity = dict(corpus=corpus, release=RELEASE, order=1, file=name, url=base + name,
                    total_file="totalcounts-1", total_url=base + "totalcounts-1",
                    index_url=base + f"{tag}-1-ngrams_exports.html")
    pins = ("generation", "size", "total_generation", "total_size")
    require(set(entry) == set(identity).union(DIGESTS, pins), f"Unexpected v3 manifest fields for {corpus}")
    require(all(entry[field] == value for field, value in identity.items()) and type(entry["order"]) is int,
            f"Wrong v3 shard or corpus identity for {corpus}")
    for field, length in DIGESTS.items():
        require(isinstance(entry[field], str) and re.fullmatch(f"[0-9a-f]{{{length}}}", entry[field]),
                f"Invalid {field} pin for {corpus}")
    for field in ("generation", "total_generation"):
        require(isinstance(entry[field], str) and re.fullmatch(r"[1-9][0-9]*", entry[field]),
                f"Invalid {field} for {corpus}")
    for field in ("size", "total_size"):
        require(type(entry[field]) is int and entry[field] > 0, f"Invalid {field} for {corpus}")
    return entry


def check_rows(rows, start):
    require(isinstance(rows, list) and len(rows) == LAST - start + 1, "Wrong count calendar length")
    complete_totals = True
    for year, row in enumerate(rows, start):
        require(isinstance(row, list) and len(row) == 4 and type(row[0]) is int and row[0] == year,
                "Wrong annual count order")
        _, first, second, total = row
        for value in (first, second, total):
            require(value is None or isinstance(value, str) and INTEGER.fullmatch(value),
                    "Counts and totals must be exact decimal integer strings")
        if total is None:
            require(first is None and second is None, "A count without annual exposure is invalid")
            complete_totals = False
        else:
            require(total != "0" and all(value is None or int(value) <= int(total)
                                         for value in (first, second)), "Invalid annual count or total")
    return complete_totals


def project_rows(terms, start, source_rows):
    index = {}
    for row in source_rows:
        key = row["year"], row["ngram"]
        require(row["ngram"] in terms and start <= row["year"] <= LAST and row["order"] == 1,
                "Unexpected v3 annual count identity")
        require(key not in index, "Duplicate v3 annual count cell")
        index[key] = row
    require(len(index) == 2 * (LAST - start + 1), "Incomplete v3 annual count ledger")
    rows = []
    for year in range(start, LAST + 1):
        first, second = (index[year, term] for term in terms)
        total = first["order_total"]
        require(total == second["order_total"], "One-gram total differs across terms")
        rows.append([year, *(None if cell["match_count"] is None else str(cell["match_count"])
                             for cell in (first, second)), str(total) if total else None])
    check_rows(rows, start)
    return rows


def source_metadata(raw, entry, known):
    return dict(
        release=RELEASE, order=1, manifest_sha256=sha(raw),
        shard_sha256=entry["sha256"], totals_sha256=entry["total_sha256"],
        index_sha256=entry["index_sha256"], shard_url=entry["url"], totals_url=entry["total_url"],
        index_url=entry["index_url"], shard_generation=entry["generation"],
        totals_generation=entry["total_generation"], exact_keys=known,
    )


def series_entry(language, case, rows, denominator, source):
    corpus, _, start, *terms = case
    return dict(language=language, corpus=corpus, edition="v3", start=start, end=LAST, terms=terms,
                denominator=denominator, rows=rows, source=source)


def read_manifest(corpus):
    path = SOURCE_DIR / f"{corpus}.json"
    raw = path.read_bytes()
    return raw, manifest_entry(raw, corpus)


def replay_one(archives, language):
    case = CASES[language]
    corpus, _, start, *terms = case
    tag, _ = SHARDS[corpus]
    raw, entry = read_manifest(corpus)
    folder = archives / tag
    manifest = folder / "manifest.json"
    require(manifest.read_bytes() == raw, f"Public and raw-host manifest differ for {corpus}")
    require(sha((archives / f"{tag}.html").read_bytes()) == entry["index_sha256"],
            f"Index digest mismatch for {corpus}")
    total = (folder / entry["total_file"]).read_bytes()
    require(len(total) == entry["total_size"] and hashlib.md5(total, usedforsecurity=False).hexdigest() ==
            entry["total_md5"], f"Totals metadata mismatch for {corpus}")
    report = analyze_v3(manifest, corpus=corpus, release=RELEASE, roster={corpus: terms}, start_year=start,
                        endpoint=LAST, pairs="none")
    counts = report["count_source"]
    metadata = report["groups"][0]["comparability"]
    require(counts["manifest_sha256"] == sha(raw), f"Scanned a different manifest for {corpus}")
    rows = project_rows(terms, start, counts["rows"])
    known = [term for term in terms if counts["records"][term] is not None]
    source = source_metadata(raw, entry, known)
    return series_entry(language, case, rows, metadata["status"], source)


def validate(payload):
    require(set(payload) == {"schema", "series"} and payload["schema"] == "language-counts/1"
            and len(payload["series"]) == len(CASES), "Expected eight v3 count series")
    for entry, (language, case) in zip(payload["series"], CASES.items(), strict=True):
        raw, manifest = read_manifest(case[0])
        rows, source = entry["rows"], entry["source"]
        known = source["exact_keys"]
        terms = list(case[3:])
        require(isinstance(known, list) and known == [term for term in terms if term in known],
                f"Invalid exact-key state for {language}")
        for position, term in enumerate(terms, 1):
            require(term in known or all(row[position] is None for row in rows),
                    f"Returned count for an unobserved key in {language}")
        complete = check_rows(rows, case[2])
        status = "verified" if len(known) == len(terms) and complete else "unknown"
        require(entry == series_entry(language, case, rows, status, source_metadata(raw, manifest, known)),
                f"Unexpected v3 public identity for {language}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Directory of local v3 manifests and pinned raw files")
    parser.add_argument("--check", action="store_true", help="Verify the pinned public artifact without writing")
    parser.add_argument("--pilot", choices=CASES, help="Replay one language and report it without writing")
    args = parser.parse_args(argv)
    if args.check and args.pilot or args.archives is None and (args.pilot or not args.check):
        parser.error("Use --check, --archives, or --archives with --pilot")
    if args.pilot:
        result = replay_one(args.archives, args.pilot)
        print(f"{result['language']}: {len(result['rows'])} annual rows, denominator={result['denominator']}, "
              f"exact keys={len(result['source']['exact_keys'])}, manifest={result['source']['manifest_sha256']}")
        return
    if args.archives is None:
        payload = decode(OUTPUT.read_bytes())
    else:
        payload = dict(schema="language-counts/1", series=[replay_one(args.archives, language) for language in CASES])
    validate(payload)
    data = render(payload)
    digest = sha(data)
    require(COUNTS_SHA256 in (None, digest), "Replay differs from the public projection pin")
    if args.check:
        require(OUTPUT.read_bytes() == data, "Public v3 counts differ from full local replay")
    else:
        OUTPUT.write_bytes(data)
    print(f"Verified {len(payload['series'])} v3 series; public projection SHA-256 {digest}")


if __name__ == "__main__":
    main()
