"""Verify the public review projection with synthetic input and a local artifact."""

import hashlib
import importlib
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def review_tool(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    return importlib.import_module("review_evidence")


@pytest.fixture
def trial(review_tool, tmp_path):
    raw = """# sent_id = private-synthetic-locator
# text = synthetic-context-export-canary
1\tclé\t_\tNOUN\t_\t_\t0\troot\t_\t_
2\tclef\t_\tADJ\t_\t_\t1\tdep\t_\t_
3\tClé\t_\tNOUN\t_\t_\t1\tdep\t_\t_
4\tcle\u0301\t_\tNOUN\t_\t_\t1\tdep\t_\t_
5\tunclé\t_\tNOUN\t_\t_\t1\tdep\t_\t_
6\tclé\t_\tPROPN\t_\t_\t1\tdep\t_\t_

# sent_id = synthetic-locator-2
1-2\tclé\t_\t_\t_\t_\t_\t_\t_\t_
1\tcl\t_\tNOUN\t_\t_\t0\troot\t_\t_
2\té\t_\tNOUN\t_\t_\t1\tdep\t_\t_
3\tcle\t_\tNOUN\t_\t_\t1\tdep\t_\tSpaceAfter=No
4\tf\t_\tNOUN\t_\t_\t1\tdep\t_\t_
5\tcle\t_\tNOUN\t_\t_\t1\tdep\t_\t_
6\tf\t_\tNOUN\t_\t_\t1\tdep\t_\t_

""".encode("utf-8")
    (tmp_path / "fr.conllu").write_bytes(raw)
    cases = [case for case in review_tool.source_cases() if case["case_id"] == "fr/fr"]
    pins = {"fr": hashlib.sha256(raw).hexdigest()}
    return tmp_path / "review-data.js", cases, pins


def test_projection_counts_all_kinds_without_publishing_examples(review_tool, trial):
    artifact, cases, pins = trial
    review_tool.run(artifact, artifact.parent, False, cases, pins)
    public = artifact.read_text(encoding="utf-8")

    for marker in ("private-synthetic-locator", "synthetic-context-export-canary", "unclé",
                   "reader_id", "sent_id", "word_ids", "evidence_id", "rationale"):
        assert marker not in public
    result = review_tool.build(artifact.parent, cases, pins)["cases"][0]
    assert result["status"] == "pending"
    assert result["source"]["sha256"] == pins["fr"]
    assert result["source"]["url"].endswith("/r2.16/fr_gsd-ud-test.conllu")
    assert result["terms"] == [
        dict(form="clé", word=2, multiword=1, split=0, embedded=1, joined_split=0, upos={"NOUN": 1, "PROPN": 1}),
        dict(form="clef", word=1, multiword=0, split=2, embedded=0, joined_split=1, upos={"ADJ": 1}),
    ]
    review_tool.run(artifact, artifact.parent, True, cases, pins)


def test_wrong_hash_refuses_replay(review_tool, trial):
    artifact, cases, _ = trial
    with pytest.raises(ValueError, match="pinned UD test split digest"):
        review_tool.run(artifact, artifact.parent, False, cases, {"fr": "0" * 64})
    assert not artifact.exists()


@pytest.mark.parametrize(("key", "value"), [("status", "comparable"), ("sent_id", "synthetic-locator")])
def test_unrecognized_or_non_pending_payload_rejected(review_tool, trial, key, value):
    artifact, cases, pins = trial
    payload = review_tool.build(artifact.parent, cases, pins)
    payload["cases"][0][key] = value
    with pytest.raises(ValueError, match="review case or provenance"):
        review_tool.check(review_tool.serialize(payload), cases, pins)


def test_plausible_wrong_counts_are_rejected_by_archive_replay(review_tool, trial):
    artifact, cases, pins = trial
    payload = review_tool.build(artifact.parent, cases, pins)
    term = payload["cases"][0]["terms"][0]
    term["word"] += 1
    term["upos"]["NOUN"] += 1
    artifact.write_bytes(review_tool.serialize(payload))
    review_tool.run(artifact, None, True, cases, pins)
    with pytest.raises(ValueError, match="differs from pinned archive replay"):
        review_tool.run(artifact, artifact.parent, True, cases, pins)


def test_checked_in_review_artifact_cli():
    result = subprocess.run([sys.executable, ROOT / "scripts" / "review_evidence.py", "--check"],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


def test_supplement_keeps_clues_separate_without_source_text(review_tool, trial, monkeypatch):
    artifact, cases, _ = trial
    raw = (artifact.parent / "fr.conllu").read_bytes()
    name = "fr_gsd-ud-train.conllu"
    (artifact.parent / name).write_bytes(raw)
    source = dict(case_id="fr/fr", language="fr", treebank="French-GSD", split="train", file=name,
                  independent_reference=False, release="UD v2.16", size=len(raw),
                  release_repository_url="https://example.org", sha256=review_tool.sha256(raw))
    monkeypatch.setattr(review_tool, "supplement_catalog", lambda: ("a" * 64, [source]))
    public = review_tool.supplementary_projection(artifact.parent, cases)
    assert b'"split": "train"' in public and b'"joined_split": 1' in public
    for marker in (b"private-synthetic-locator", b"synthetic-context-export-canary", b"sent_id", b"reader_id"):
        assert marker not in public
    source["independent_reference"] = True
    with pytest.raises(ValueError, match="dependent"):
        review_tool.supplementary_projection(artifact.parent, cases)


def test_supplement_bytes_are_pinned_for_offline_check(review_tool, tmp_path, monkeypatch):
    path = tmp_path / "supplement-data.js"
    path.write_bytes(review_tool.SUPPLEMENT_OUTPUT.read_bytes().replace(b'"word": 0', b'"word": 9', 1))
    monkeypatch.setattr(review_tool, "SUPPLEMENT_OUTPUT", path)
    with pytest.raises(ValueError, match="digest mismatch"):
        review_tool.check_published()
