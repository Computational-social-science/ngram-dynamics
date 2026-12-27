"""Exercise the private language-review CLI with invented CoNLL-U tokens."""

import csv
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "language_review.py"


def command(*arguments, succeeds=True):
    result = subprocess.run([sys.executable, SCRIPT, *map(str, arguments)],
                            capture_output=True, encoding="utf-8", check=False)
    assert (result.returncode == 0) == succeeds, result.stderr
    return json.loads(result.stdout) if succeeds else result.stderr


def ud_text(sent_id, *words):
    rows = [f"# sent_id = {sent_id}"]
    for index, form, upos, misc in words:
        head, relation = (0, "root") if index == 1 else (1, "dep") if isinstance(index, int) else ("_", "_")
        rows.append(f"{index}\t{form}\t_\t{upos}\t_\t_\t{head}\t{relation}\t_\t{misc}")
    return "\n".join(rows) + "\n\n"


@pytest.fixture
def package(tmp_path):
    ud = tmp_path / "ud"
    ud.mkdir()
    (ud / "fr.conllu").write_text(
        ud_text("fr-1", (1, "clé", "NOUN", "_"), (2, "clef", "NOUN", "_"), (3, "Clé", "NOUN", "_"))
        + ud_text("fr-2", (1, "clé", "ADJ", "_")), encoding="utf-8")
    (ud / "zh.conllu").write_text(
        ud_text("zh-1", (1, "电脑", "NOUN", "_"), (2, "计算", "VERB", "SpaceAfter=No"),
                (3, "机", "NOUN", "_")), encoding="utf-8")
    (ud / "he.conllu").write_text(
        ud_text("he-1", ("1-2", "טלוויזיה", "_", "_"), (1, "טל", "NOUN", "_"),
                (2, "וויזיה", "NOUN", "_"), (3, "לטלויזיה", "NOUN", "_")), encoding="utf-8")
    target = tmp_path / "private"
    prepared = command("prepare", ud, target, "--per-kind", "1")
    return target, prepared["package_sha256"], json.loads((target / "contexts.json").read_bytes())


def summarize(package, *arguments, succeeds=True):
    target, fingerprint, _ = package
    return command("summarize", target, "--package-sha256", fingerprint, *arguments, succeeds=succeeds)


def update_sheet(path, case_id, **fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        columns = reader.fieldnames
    row, = [row for row in rows if row["case_id"] == case_id]
    row.update(fields)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def opinion(package, *, case_id="fr/fr", role="reader-a", reader_id="p001",
            status="restricted", scope="Computing contexts", **overrides):
    target, _, index = package
    case, = [case for case in index["cases"] if case["case_id"] == case_id]
    evidence = " ".join(item["evidence_id"] for item in case["contexts"] if item["kind"] == "word")
    fields = dict(reader_id=reader_id, independent="yes", decision=status, scope=scope,
                  evidence_ids=evidence, rationale="Synthetic exercise of the editing workflow.")
    update_sheet(target / (role + ".csv"), case_id, **(fields | overrides))


def case_result(summary, case_id):
    result, = [case for case in summary["cases"] if case["case_id"] == case_id]
    return result


def test_prepare_exact_matches_and_boundary_clues(package, tmp_path):
    target, fingerprint, index = package
    assert len(index["cases"]) == 9
    fr = case_result(index, "fr/fr")
    zh = case_result(index, "zh/zh")
    he = case_result(index, "he/iw")
    expected_digest = hashlib.sha256((tmp_path / "ud" / "fr.conllu").read_bytes()).hexdigest()
    assert fr["source"]["sha256"] == expected_digest
    assert fr["counts"]["clé"]["word"] == 2
    assert len(fr["contexts"]) == 2
    assert [(r["form"], r["sent_id"], r["word_ids"], r["upos"]) for r in fr["contexts"]] == [
        ("clé", "fr-1", [1], ["NOUN"]), ("clef", "fr-1", [2], ["NOUN"])]
    split, = [r for r in zh["contexts"] if r["form"] == "计算机"]
    assert split["kind"] == "split" and split["word_ids"] == [2, 3] and split["joined_surface"]
    assert zh["counts"]["计算机"]["word"] == 0
    assert [(r["form"], r["kind"]) for r in he["contexts"]] == [("טלוויזיה", "multiword"), ("טלויזיה", "embedded")]
    assert "p001" not in (target / "reader-b.csv").read_text(encoding="utf-8-sig")
    summary = summarize(package)
    assert all(case["decision"] == "pending" for case in summary["cases"])
    assert case_result(summary, "zh/zh")["exact_word_forms"] == ["电脑"]
    assert case_result(summary, "en/en-US")["source_status"] == "missing"
    second = command("prepare", tmp_path / "ud", tmp_path / "second", "--per-kind", "1")
    assert second["package_sha256"] == fingerprint


@pytest.mark.parametrize(("problem", "message"), [
    ("same reader", "distinct"),
    ("no evidence", "evidence"),
    ("wrong case evidence", "evidence"),
    ("tampered identity", "template"),
    ("missing form", "both forms"),
])
def test_invalid_completed_reviews(package, problem, message):
    target, _, index = package
    opinion(package)
    if problem == "same reader":
        opinion(package, role="reader-b", reader_id="P001")
    elif problem == "no evidence":
        opinion(package, role="reader-b", reader_id="p002", evidence_ids="")
    elif problem == "wrong case evidence":
        wrong = case_result(index, "zh/zh")["contexts"][0]["evidence_id"]
        opinion(package, role="reader-b", reader_id="p002", evidence_ids=wrong)
    elif problem == "tampered identity":
        update_sheet(target / "reader-a.csv", "fr/fr", first="Clé")
    else:
        opinion(package, case_id="zh/zh", status="comparable")
    assert message in summarize(package, succeeds=False)


def test_index_tampering_is_detected(package):
    target, _, _ = package
    with (target / "contexts.json").open("ab") as stream:
        stream.write(b" ")
    assert "digest" in summarize(package, succeeds=False)


def test_two_independent_readers_agree_on_restricted_scope(package):
    target, _, _ = package
    opinion(package)
    assert "p001" not in (target / "reader-b.csv").read_text(encoding="utf-8-sig")
    opinion(package, role="reader-b", reader_id="p002")
    report = case_result(summarize(package), "fr/fr")
    assert report["decision"] == "restricted" and report["scope"] == "Computing contexts"


@pytest.mark.parametrize("conflict", ["decision", "scope"])
def test_conflict_stays_pending_until_third_reader_resolves(package, conflict):
    target, _, _ = package
    opinion(package)
    overrides = {"status": "exclude"} if conflict == "decision" else {"scope": "Household contexts"}
    opinion(package, role="reader-b", reader_id="p002", **overrides)
    arbiter = target / "adjudicator.csv"
    pending = summarize(package, "--adjudication-sheet", arbiter)
    assert case_result(pending, "fr/fr")["decision"] == "pending"
    opinion(package, role="adjudicator", reader_id="p001", status="exclude")
    assert "distinct" in summarize(package, "--adjudicator", arbiter, succeeds=False)
    opinion(package, role="adjudicator", reader_id="p003", status="exclude")
    resolved = case_result(summarize(package, "--adjudicator", arbiter), "fr/fr")
    assert resolved["decision"] == "exclude"
    update_sheet(target / "reader-b.csv", "fr/fr", rationale="An amended synthetic rationale.")
    assert "template" in summarize(package, "--adjudicator", arbiter, succeeds=False)



@pytest.fixture
def supplement(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    tool = importlib.import_module("language_review")
    directory = tmp_path / "registered"
    directory.mkdir()
    raw = ud_text("extra-fr", (1, "clef", "NOUN", "_"), (2, "cléclé", "NOUN", "_")).encode("utf-8")
    filename = "fr_gsd-ud-dev.conllu"
    (directory / filename).write_bytes(raw)
    catalog = dict(schema="ngram-language-supplements/1", sources=[
        dict(case_id="fr/fr", language="fr", file=filename, split="dev",
             publisher="Universal Dependencies", treebank="French-GSD", release="UD v2.16",
             independent_reference=False, size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    ])
    catalog_file = tmp_path / "catalog.json"
    catalog_file.write_text(json.dumps(catalog), encoding="utf-8")
    monkeypatch.setattr(tool, "SUPPLEMENT_CATALOG", catalog_file)
    return tool, directory, catalog_file


def test_supplements_preserve_base_and_bind_review_evidence(package, supplement, tmp_path):
    tool, directory, catalog = supplement
    private = tmp_path / "with-supplements"
    receipt = tool.prepare(tmp_path / "ud", private, 1, supplements=directory)
    index = json.loads((private / "contexts.json").read_bytes())
    enriched = (private, receipt["package_sha256"], index)
    assert index["supplement_catalog_sha256"] == hashlib.sha256(catalog.read_bytes()).hexdigest()
    assert [case["case_id"] for case in index["cases"] if "supplements" in case] == ["fr/fr"]
    original = case_result(package[2], "fr/fr")
    added = case_result(index, "fr/fr")
    assert {key: value for key, value in added.items() if key != "supplements"} == original
    record, = added["supplements"]
    assert record["source"]["publisher"] == "Universal Dependencies"
    assert record["source"]["split"] == "dev"
    assert record["counts"]["clé"]["word"] == 0 and record["counts"]["clef"]["word"] == 1
    embedded, = [context for context in record["contexts"] if context["kind"] == "embedded"]
    assert embedded["surface"] == "cléclé" and embedded["match_offsets"] == [[0, 3], [3, 6]]
    assert all(context["source"] == record["source"]["file"] for context in record["contexts"])
    assert not {context["evidence_id"] for context in original["contexts"]}.intersection(
        context["evidence_id"] for context in record["contexts"]
    )

    exact, = [context["evidence_id"] for context in record["contexts"] if context["kind"] == "word"]
    opinion(enriched, status="comparable", evidence_ids=f'{original["contexts"][0]["evidence_id"]} {exact}')
    opinion(enriched, role="reader-b", reader_id="p002", status="comparable",
            evidence_ids=f'{original["contexts"][0]["evidence_id"]} {exact}')
    result = case_result(summarize(enriched), "fr/fr")
    assert result["decision"] == "comparable" and result["supplement_exact_word_forms"] == ["clef"]
    opinion(enriched, status="comparable", evidence_ids=f'{embedded["evidence_id"]} {exact}')
    assert "both forms" in summarize(enriched, succeeds=False)


@pytest.mark.parametrize(("problem", "message"), [
    ("wrong digest", "registered supplement digest"),
    ("excluded case", "supplemental case or file"),
])
def test_invalid_supplement_cannot_create_a_packet(package, supplement, tmp_path, problem, message):
    tool, directory, catalog_file = supplement
    catalog = json.loads(catalog_file.read_bytes())
    if problem == "wrong digest":
        path = directory / catalog["sources"][0]["file"]
        path.write_bytes(path.read_bytes().replace(b"clef", b"claf"))
    else:
        catalog["sources"][0]["case_id"] = "en/en-US"
        catalog_file.write_text(json.dumps(catalog), encoding="utf-8")
    output = tmp_path / "invalid"
    with pytest.raises(ValueError, match=message):
        tool.prepare(tmp_path / "ud", output, 1, supplements=directory)
    assert not output.exists()
