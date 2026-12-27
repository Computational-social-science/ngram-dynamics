"""Prepare and reconcile private language reviews using local CoNLL-U files."""

import argparse
import csv
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from check_external import TREEBANKS


REVIEW_TABLE = Path(__file__).resolve().parents[1] / "docs" / "language-review.csv"
SCHEMA = "ngram-language-review/1"
SUPPLEMENT_CATALOG = REVIEW_TABLE.with_name("language-supplements.json")
SUPPLEMENT_CASES = frozenset(("en/en", "fr/fr", "de/de", "it/it", "zh/zh", "he/iw"))
KINDS = ("word", "multiword", "split", "embedded")
DECISIONS = ("pending", "comparable", "restricted", "exclude")
OPINION = ("reader_id", "independent", "decision", "scope", "rationale", "evidence_ids")
TEMPLATE = ("case_id", "language", "corpus", "first", "second", "review_question", "role", "package_sha256")
ARBITRATION = TEMPLATE + ("opinions_sha256", "reader_a_opinion", "reader_b_opinion")


@dataclass(frozen=True)
class Word:
    index: int
    form: str
    upos: str
    joined_to_next: bool


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def read_csv(path, required):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames is None or tuple(reader.fieldnames) != required:
            raise ValueError(f"Unexpected review CSV columns in {path.name}")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"Incomplete review CSV row in {path.name}")
    return rows


def source_cases():
    columns = TEMPLATE[1:6] + ("reader_a", "reader_b", "adjudication", "evidence_reference")
    result = []
    keys = set()
    for row in read_csv(REVIEW_TABLE, columns):
        lang, corpus = row["language"], row["corpus"]
        key = f"{lang}/{corpus}"
        terms = (row["first"], row["second"])
        if lang not in TREEBANKS or not corpus or key in keys or not all(terms) or terms[0] == terms[1]:
            raise ValueError("Invalid review case identity")
        keys.add(key)
        result.append(dict(case_id=key, **{column: row[column] for column in TEMPLATE[1:6]}))
    if not result:
        raise ValueError("The review table is empty")
    return result


def _sentence(block):
    lines = [line for line in block.splitlines() if line]
    identifiers = [line.removeprefix("# sent_id = ").strip()
                   for line in lines if line.startswith("# sent_id = ")]
    words, multiwords = {}, []
    for line in lines:
        if line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != 10 or not cells[1]:
            raise ValueError("Malformed CoNLL-U token row")
        token_id, form, _, upos, _, _, _, _, _, misc = cells
        if re.fullmatch(r"[1-9][0-9]*", token_id):
            index = int(token_id)
            if index != len(words) + 1:
                raise ValueError("Expected consecutive CoNLL-U syntactic IDs")
            words[index] = Word(index, form, upos, "SpaceAfter=No" in misc.split("|"))
        elif re.fullmatch(r"[1-9][0-9]*-[1-9][0-9]*", token_id):
            first, last = map(int, token_id.split("-"))
            multiwords.append((first, last, form))
        elif not re.fullmatch(r"(?:0|[1-9][0-9]*)\.[1-9][0-9]*", token_id):
            raise ValueError("Invalid CoNLL-U token ID")
    return identifiers, words, multiwords


def sentences(raw):
    """Yield verified locators and syntactic words, retaining multiword ranges."""
    seen = set()
    for block in re.split(r"\n[ \t]*\n", raw.decode("utf-8").replace("\r\n", "\n")):
        identifiers, words, multiwords = _sentence(block)
        if not words and not multiwords:
            continue
        if len(identifiers) != 1 or not identifiers[0] or identifiers[0] in seen:
            raise ValueError("Each CoNLL-U sentence needs a unique sent_id")
        if any(not 1 <= first < last <= len(words) for first, last, _ in multiwords):
            raise ValueError("CoNLL-U multiword range is outside its sentence")
        sid = identifiers[0]
        seen.add(sid)
        yield sid, words, multiwords


def split_matches(term, words):
    for start in words:
        combined = ""
        for end in range(start, min(start + len(term), len(words) + 1)):
            combined += words[end].form
            if not term.startswith(combined):
                break
            if term == combined:
                if end > start:
                    yield "split", start, end
                break


def occurrences(term, words, multiwords):
    for index, word in words.items():
        if word.form == term:
            yield "word", index, index
        elif term in word.form:
            yield "embedded", index, index
    ranges = {(first, last) for first, last, form in multiwords if form == term}
    for first, last in sorted(ranges):
        yield "multiword", first, last
    for kind, first, last in split_matches(term, words):
        if (first, last) not in ranges:
            yield kind, first, last


def joined_surface(kind, words, first, last):
    return kind == "multiword" or (kind == "split"
                                   and all(words[index].joined_to_next for index in range(first, last)))


def match_offsets(term, kind, matched):
    surface = term if kind == "multiword" else "".join(word.form for word in matched)
    offsets = [[start, start + len(term)] for start in range(len(surface)) if surface.startswith(term, start)]
    return dict(surface=surface, match_offsets=offsets)


def collect(raw, terms, limit, *, include_offsets=False):
    counts = {term: dict.fromkeys(KINDS, 0) for term in terms}
    examples = {term: {kind: [] for kind in KINDS} for term in terms}
    for sid, words, multiwords in sentences(raw):
        for term in terms:
            for kind, first, last in occurrences(term, words, multiwords):
                counts[term][kind] += 1
                if len(examples[term][kind]) == limit:
                    continue
                matched = [words[index] for index in range(first, last + 1)]
                window = range(max(1, first - 3), min(len(words), last + 3) + 1)
                context = dict(
                    form=term, kind=kind, sent_id=sid, word_ids=[word.index for word in matched],
                    upos=[word.upos for word in matched], matched_word_forms=[word.form for word in matched],
                    joined_surface=joined_surface(kind, words, first, last),
                    context=[dict(word_id=index, form=words[index].form) for index in window],
                )
                if include_offsets:
                    context.update(match_offsets(term, kind, matched))
                examples[term][kind].append(context)
    return counts, examples


def index_contexts(directory, cases, limit):
    if not directory.is_dir():
        raise ValueError("The CoNLL-U directory does not exist")
    for lang in sorted({case["language"] for case in cases}):
        language_cases = [case for case in cases if case["language"] == lang]
        terms = sorted({case[column] for case in language_cases for column in ("first", "second")})
        path = directory / f"{lang}.conllu"
        if path.is_file():
            raw = path.read_bytes()
            fingerprint = sha256(raw)
            counts, samples = collect(raw, terms, limit)
        else:
            fingerprint = None
            counts = {term: dict.fromkeys(KINDS, 0) for term in terms}
            samples = {term: {kind: [] for kind in KINDS} for term in terms}
        for case in language_cases:
            case_terms = (case["first"], case["second"])
            hits = [hit for term in case_terms for kind in KINDS for hit in samples[term][kind]]
            case["counts"] = {term: counts[term] for term in case_terms}
            case["source"] = dict(file=path.name, sha256=fingerprint, treebank=TREEBANKS[lang][0],
                                  expected_release="UD v2.16", status="supplied" if fingerprint else "missing")
            case["contexts"] = [dict(hit, evidence_id=f'{case["case_id"]}/{i}')
                                for i, hit in enumerate(hits, start=1)]


def supplement_catalog():
    raw = SUPPLEMENT_CATALOG.read_bytes()
    catalog = json.loads(raw)
    if catalog.get("schema") != "ngram-language-supplements/1" or not catalog.get("sources"):
        raise ValueError("Invalid language supplement catalog")
    return sha256(raw), catalog["sources"]


def supplement_bytes(directory, source):
    filename = source["file"]
    split = source["split"]
    if split not in ("dev", "train", "test") or not re.fullmatch(r"[a-z0-9_]+-ud-" + split + r"\.conllu", filename):
        raise ValueError("Invalid supplemental file identity")
    if source["release"] != "UD v2.16" or source["independent_reference"] is not False:
        raise ValueError("Supplement must record its UD release and dependent source relationship")
    raw = (directory / filename).read_bytes()
    if len(raw) != source["size"] or sha256(raw) != source["sha256"]:
        raise ValueError(f"{filename} does not match the registered supplement digest and size")
    return raw


def index_supplements(directory, cases, limit):
    fingerprint, sources = supplement_catalog()
    target_cases = {case["case_id"]: case for case in cases if case["case_id"] in SUPPLEMENT_CASES}
    seen_files = set()
    for source in sources:
        case = target_cases.get(source["case_id"])
        filename = source["file"]
        if case is None or source["language"] != case["language"] or filename in seen_files:
            raise ValueError("Unexpected or duplicate supplemental case or file")
        seen_files.add(filename)
        raw = supplement_bytes(directory, source)
        terms = (case["first"], case["second"])
        counts, samples = collect(raw, terms, limit, include_offsets=True)
        hits = [hit for term in terms for kind in KINDS for hit in samples[term][kind]]
        contexts = [dict(hit, source=filename, evidence_id=f'{case["case_id"]}/{filename}/{i}')
                    for i, hit in enumerate(hits, start=1)]
        case.setdefault("supplements", []).append(dict(source=source, counts=counts, contexts=contexts))
    return fingerprint


def template(case, role, fingerprint):
    row = {key: case[key] for key in TEMPLATE[:-2]}
    return dict(row, role=role, package_sha256=fingerprint)


def write_sheet(path, columns, templates):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns + OPINION)
        writer.writeheader()
        writer.writerows(dict(row, decision="pending") for row in templates)


def prepare(directory, output, limit, *, supplements=None):
    cases = source_cases()
    index_contexts(directory, cases, limit)
    index = dict(schema=SCHEMA, review_table_sha256=sha256(REVIEW_TABLE.read_bytes()),
                 per_kind_limit=limit, cases=cases)
    if supplements is not None:
        index["supplement_catalog_sha256"] = index_supplements(supplements, cases, limit)
    data = json_bytes(index)
    fingerprint = sha256(data)
    output.mkdir()
    (output / "contexts.json").write_bytes(data)
    for role in ("reader-a", "reader-b"):
        write_sheet(output / f"{role}.csv", TEMPLATE, [template(case, role, fingerprint) for case in cases])
    return dict(package_sha256=fingerprint, cases=len(cases), context_file="contexts.json")


def read_sheet(path, columns, templates):
    source = read_csv(path, columns + OPINION)
    if len(source) != len(templates):
        raise ValueError(f"Unexpected number of review cases in {path.name}")
    rows = {}
    for row in source:
        key = row["case_id"]
        expected = templates.get(key)
        if key in rows or expected is None or any(row[field] != expected[field] for field in columns):
            raise ValueError(f"Review template changed in {path.name}")
        rows[key] = {field: row[field].strip() for field in OPINION}
    return rows


def validate_opinion(opinion, case):
    key = case["case_id"]
    decision = opinion["decision"]
    if decision not in DECISIONS:
        raise ValueError(f"{key} has an invalid review decision")
    if decision == "pending":
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,39}", opinion["reader_id"]):
        raise ValueError(f"{key} requires a pseudonymous reader ID")
    if opinion["independent"] != "yes" or not opinion["scope"] or not opinion["rationale"]:
        raise ValueError(f"{key} requires an independent opinion, scope and rationale")
    ids = opinion["evidence_ids"].split()
    evidence = {item["evidence_id"]: item
                for source in (case, *case.get("supplements", [])) for item in source["contexts"]}
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= evidence.keys():
        raise ValueError(f"{key} requires unique evidence IDs from this case")
    supported = {evidence[key]["form"] for key in ids
                 if decision == "exclude" or evidence[key]["kind"] == "word"}
    if supported != {case["first"], case["second"]}:
        raise ValueError(f"{key} requires evidence for both forms at the claimed boundary")


def decision_result(case, decision, reason, *opinions):
    result = dict(case_id=case["case_id"], decision=decision, reason=reason,
                  source_status=case["source"]["status"],
                  exact_word_forms=[form for form, counts in case["counts"].items() if counts["word"]],
                  scope=opinions[-1]["scope"] if decision != "pending" else None,
                  evidence_ids=sorted({key for opinion in opinions for key in opinion["evidence_ids"].split()}))
    if "supplements" in case:
        result["supplement_exact_word_forms"] = sorted({
            form for source in case["supplements"] for form, counts in source["counts"].items() if counts["word"]
        })
    return result


def review_pair(case, a, b, fingerprint):
    for opinion in (a, b):
        validate_opinion(opinion, case)
    if any(opinion["decision"] == "pending" for opinion in (a, b)):
        return decision_result(case, "pending", "awaiting_independent_reviews"), None
    if a["reader_id"].casefold() == b["reader_id"].casefold():
        raise ValueError(f'{case["case_id"]} requires distinct readers')
    if (a["decision"], a["scope"]) == (b["decision"], b["scope"]):
        return decision_result(case, a["decision"], "reader_agreement", a, b), None
    adjudicator_notes = [
        {key: opinion[key] for key in ("decision", "scope", "rationale", "evidence_ids")} for opinion in (a, b)
    ]
    adjudication = dict(template(case, "adjudicator", fingerprint), opinions_sha256=sha256(json_bytes([a, b])),
                        reader_a_opinion=json.dumps(adjudicator_notes[0], ensure_ascii=False),
                        reader_b_opinion=json.dumps(adjudicator_notes[1], ensure_ascii=False))
    return decision_result(case, "pending", "awaiting_adjudication"), adjudication


def summarize(args):
    raw = (args.package / "contexts.json").read_bytes()
    if sha256(raw) != args.package_sha256:
        raise ValueError("The context index digest differs from the preparation receipt")
    index = json.loads(raw)
    if index.get("schema") != SCHEMA:
        raise ValueError("Unknown context index schema")
    cases = {case["case_id"]: case for case in index["cases"]}
    sheets = []
    for role, path in (("reader-a", args.reader_a), ("reader-b", args.reader_b)):
        templates = {key: template(case, role, args.package_sha256) for key, case in cases.items()}
        sheets.append(read_sheet(path or args.package / f"{role}.csv", TEMPLATE, templates))
    a, b = sheets
    results, disputes = {}, {}
    for key, case in cases.items():
        results[key], dispute = review_pair(case, a[key], b[key], args.package_sha256)
        if dispute is not None:
            disputes[key] = dispute
    if args.adjudication_sheet:
        write_sheet(args.adjudication_sheet, ARBITRATION, list(disputes.values()))
    if args.adjudicator:
        opinions = read_sheet(args.adjudicator, ARBITRATION, disputes)
        results.update(adjudicated(cases, opinions, a, b))
    return dict(package_sha256=args.package_sha256, cases=list(results.values()))


def adjudicated(cases, opinions, reader_a, reader_b):
    for key, opinion in opinions.items():
        validate_opinion(opinion, cases[key])
        if opinion["decision"] == "pending":
            continue
        a, b = reader_a[key], reader_b[key]
        if opinion["reader_id"].casefold() in (a["reader_id"].casefold(), b["reader_id"].casefold()):
            raise ValueError(f"{key} requires a distinct third reader")
        yield key, decision_result(cases[key], opinion["decision"], "adjudicated", a, b, opinion)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    packing = actions.add_parser("prepare", help="Write a private index and two blank reader sheets")
    packing.add_argument("ud_directory", type=Path)
    packing.add_argument("package", type=Path)
    packing.add_argument("--supplements", type=Path, help="Directory of registered UD supplemental splits")
    packing.add_argument("--per-kind", type=int, choices=range(1, 11), default=3,
                         help="Maximum examples per form and match kind")
    review = actions.add_parser("summarize", help="Collate two independent reviews and any adjudication")
    review.add_argument("package", type=Path)
    review.add_argument("--package-sha256", required=True, help="Digest printed by prepare")
    review.add_argument("--reader-a", type=Path)
    review.add_argument("--reader-b", type=Path)
    arbitration = review.add_mutually_exclusive_group()
    arbitration.add_argument("--adjudicator", type=Path)
    arbitration.add_argument("--adjudication-sheet", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            result = prepare(args.ud_directory, args.package, args.per_kind, supplements=args.supplements)
        else:
            result = summarize(args)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
