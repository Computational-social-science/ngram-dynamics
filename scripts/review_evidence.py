"""Project aggregate evidence from pinned local UD test splits into the review lab."""

import argparse
import json
from collections import Counter
from pathlib import Path

from check_external import TREEBANKS, resources
from language_review import (
    KINDS, SUPPLEMENT_CASES, joined_surface, occurrences, sentences, sha256,
    source_cases, supplement_bytes, supplement_catalog,
)


SCHEMA = "language-review/1"
OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "i18n" / "review-data.js"
PREFIX = "window.NGRAM_LAB_REVIEW = "
SUPPLEMENT_OUTPUT = OUTPUT.with_name("supplement-data.js")
SUPPLEMENT_PREFIX = "window.NGRAM_LAB_SUPPLEMENTS = "
REVIEW_DIGEST = "d06a571070c07d67328192ff4c7bcffd8c4102f7b299a4264fe6d4828990d9d4"
SUPPLEMENT_DIGEST = "be911714d72b8b3ee83093ff51f3a7e6f595362298e8bdc26c069b5f4a363a34"
# Reuse the UD SHA-256 pins from books-run-validation-0.3.0.dev1/external.json.
PINS = {
    "en": "e266e515a0a7547657ed3d90d9ba46487d6bd251f27ad4269d4e8a427c8555cd",
    "fr": "5d1743c7a9ce2908943d4a430ed9a77755e2a8d7e32d42ee0f1d6a0b528f0be8",
    "de": "bceb8e867ba3ee7f1449d44fb31538d63a514f07e6763e7d9a5ffe794407bed4",
    "es": "2a24316503a56e171f07b38cf2ec13c22e3b62a337c6dbf2d9d1a54ada2b012b",
    "it": "ddec3b61bcf8eebac21eb2d2fef2f0a6be01fae264d6cd85b5099d49bf200cb2",
    "ru": "2fbeff3006a99ac5e36d74443e7fe66073a7f5d09aa2473bf1d5f3260144324b",
    "zh": "b4984c1d8434c866c3b4e32906c941db274942ed0cde6af783939cfbeca68c99",
    "he": "9470b0e42bf04f005a7f5c5c32abd8ce87a1bb81ae977f6f3c9c17ae224c578c",
}
SOURCE_URLS = dict(resources())
UPOS = frozenset("ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X _".split())
COUNT_FIELDS = KINDS + ("joined_split",)


def aggregate(raw, terms):
    """Count each kind across the full split, without retaining source locations."""
    counts = {term: Counter() for term in terms}
    tags = {term: Counter() for term in terms}
    for _, words, ranges in sentences(raw):
        for term in terms:
            for kind, first, last in occurrences(term, words, ranges):
                counts[term][kind] += 1
                if kind == "word":
                    tags[term][words[first].upos] += 1
                if kind == "split" and joined_surface(kind, words, first, last):
                    counts[term]["joined_split"] += 1
    return {
        term: dict(form=term, **{kind: counts[term][kind] for kind in COUNT_FIELDS},
                   upos=dict(sorted(tags[term].items())))
        for term in terms
    }


def source_metadata(language, pins):
    treebank, code, *_ = TREEBANKS[language]
    return dict(treebank=treebank, release="UD v2.16", split="test",
                url=SOURCE_URLS[f"{language}.conllu"], sha256=pins[language],
                treebank_url=f"https://universaldependencies.org/treebanks/{code}/index.html",
                release_repository_url=f"https://github.com/UniversalDependencies/UD_{treebank}/tree/r2.16")


def case_record(case, terms, pins):
    return dict(case_id=case["case_id"], language=case["language"], corpus=case["corpus"],
                question=case["review_question"], terms=terms, status="pending",
                source=source_metadata(case["language"], pins))


def build(directory, cases, pins):
    by_language = {}
    for case in cases:
        by_language.setdefault(case["language"], set()).update((case["first"], case["second"]))
    results = {}
    for language, terms in by_language.items():
        path = directory / f"{language}.conllu"
        raw = path.read_bytes()
        if sha256(raw) != pins[language]:
            raise ValueError(f"{path.name} does not match the pinned UD test split digest")
        results[language] = aggregate(raw, sorted(terms))
    return dict(schema=SCHEMA, cases=[
        case_record(case, [results[case["language"]][case[key]] for key in ("first", "second")], pins)
        for case in cases
    ])


def serialize(data):
    return (PREFIX + json.dumps(data, ensure_ascii=False, indent=2) + ";\n").encode("utf-8")


def _valid_term(term, form):
    if not isinstance(term, dict) or set(term) != {"form", "upos", *COUNT_FIELDS} or term["form"] != form:
        return False
    if any(type(term[kind]) is not int or term[kind] < 0 for kind in COUNT_FIELDS):
        return False
    tags = term["upos"]
    return (term["joined_split"] <= term["split"] and isinstance(tags, dict) and tags.keys() <= UPOS
            and all(type(count) is int and count > 0 for count in tags.values())
            and sum(tags.values()) == term["word"])


def check(data, cases, pins):
    text = data.decode("utf-8")
    if not text.startswith(PREFIX) or not text.endswith(";\n"):
        raise ValueError("Unexpected review artifact wrapper")
    payload = json.loads(text[len(PREFIX):-2])
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA or set(payload) != {"schema", "cases"}:
        raise ValueError("Unexpected review artifact schema")
    rows = payload["cases"]
    if not isinstance(rows, list) or len(rows) != len(cases):
        raise ValueError("Unexpected review case inventory")
    for row, case in zip(rows, cases, strict=True):
        terms = row.get("terms") if isinstance(row, dict) else None
        if not isinstance(terms, list) or len(terms) != 2 or row != case_record(case, terms, pins):
            raise ValueError(f'Unexpected review case or provenance for {case["case_id"]}')
        if not all(_valid_term(term, case[key]) for term, key in zip(terms, ("first", "second"), strict=True)):
            raise ValueError(f'Invalid aggregate counts for {case["case_id"]}')
    if serialize(payload) != data:
        raise ValueError("Review artifact bytes are not in canonical form")


def run(artifact, archives, check_only, cases, pins):
    if check_only:
        data = artifact.read_bytes()
        check(data, cases, pins)
        if archives is not None and serialize(build(archives, cases, pins)) != data:
            raise ValueError("Review artifact differs from pinned archive replay")
        return

    data = serialize(build(archives, cases, pins))
    check(data, cases, pins)
    artifact.write_bytes(data)


def supplementary_projection(directory, cases):
    """Report selected reading aids by split, outside the frozen test sample."""
    roster = {c["case_id"]: c for c in cases if c["case_id"] in SUPPLEMENT_CASES}
    digest, sources = supplement_catalog()
    samples = []
    seen = set()
    for source in sources:
        case = roster.get(source["case_id"])
        if not case or case["language"] != source["language"] or source["file"] in seen:
            raise ValueError("Invalid supplementary inventory")
        seen.add(source["file"])
        forms = [case["first"], case["second"]]
        counts = aggregate(supplement_bytes(directory, source), forms)
        terms = [counts[form] for form in forms]
        if not all(_valid_term(term, form) for term, form in zip(terms, forms, strict=True)):
            raise ValueError("Invalid supplementary counts")
        row = {k: source[k] for k in ("case_id", "treebank", "split", "release_repository_url", "sha256")}
        samples.append(dict(**row, terms=terms))
    data = dict(schema="language-supplements/1", catalog_sha256=digest, samples=samples)
    return (SUPPLEMENT_PREFIX + json.dumps(data, ensure_ascii=False, indent=2) + ";\n").encode("utf-8")


def check_published():
    if sha256(OUTPUT.read_bytes()) != REVIEW_DIGEST or sha256(SUPPLEMENT_OUTPUT.read_bytes()) != SUPPLEMENT_DIGEST:
        raise ValueError("Published review projection digest mismatch")
    payload = json.loads(SUPPLEMENT_OUTPUT.read_bytes().decode("utf-8")[len(SUPPLEMENT_PREFIX):-2])
    if payload["catalog_sha256"] != supplement_catalog()[0]:
        raise ValueError("Supplementary source catalog changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Directory of the pinned local UD v2.16 splits")
    parser.add_argument("--check", action="store_true", help="Check the artifact, optionally replaying the archives")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="Review artifact path")
    parser.add_argument("--supplements", type=Path, help="Replay the separate local reading aids")
    args = parser.parse_args()
    if not args.check and args.archives is None:
        parser.error("generation requires --archives")
    if args.supplements and args.output != OUTPUT:
        parser.error("--supplements applies to the published projections only")
    try:
        cases = source_cases()
        if args.check and args.output == OUTPUT:
            check_published()
        extra = supplementary_projection(args.supplements, cases) if args.supplements else None
        if args.check and extra and SUPPLEMENT_OUTPUT.read_bytes() != extra:
            raise ValueError("Supplementary projection differs from archive replay")
        run(args.output, args.archives, args.check, cases, PINS)
        if not args.check and extra:
            SUPPLEMENT_OUTPUT.write_bytes(extra)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(f'{"Checked" if args.check else "Wrote"} {args.output}')


if __name__ == "__main__":
    main()
