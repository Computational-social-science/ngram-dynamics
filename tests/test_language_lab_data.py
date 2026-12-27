"""Independent small controls for the offline language-lab exporter."""

import json
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


BUILDER = Path(__file__).resolve().parents[1] / "scripts" / "build_language_lab.py"


@pytest.fixture
def lab():
    return runpy.run_path(str(BUILDER))


def test_dense_rows_preserve_spelling_and_exact_values(lab):
    selected = [(2001, "SOLO", "0.000"), (2000, "solo", "1.20e-6"),
                (2001, "solo", ""), (2000, "SOLO", ".2")]
    assert lab["dense_rows"](selected, ["solo", "SOLO"], 2000, 2001) == [
        [2000, "1.20e-6", ".2"], [2001, None, "0.000"]]


@pytest.mark.parametrize("bad", [(2000, "solo", "NaN"), (2000, "solo", "-0.3"),
                                 (2000, "solo", "0.1 "), (2002, "solo", "0.1"),
                                 (2000, "third", "0.1")])
def test_invalid_cells_stop_export(lab, bad):
    with pytest.raises(ValueError):
        lab["dense_rows"]([bad, (2000, "SOLO", ""), (2000, "solo", ".1")],
                          ["solo", "SOLO"], 2000, 2000)


def test_missing_complete_public_cell_is_not_an_inferred_zero(lab):
    with pytest.raises(ValueError, match="Incomplete"):
        lab["dense_rows"]([(2000, "x", "0")], ["x", "y"], 2000, 2000)


def test_request_identity_binds_order_control_corpus_and_window(lab):
    root = "https://books.google.com/ngrams/json?"
    query = "content=x%3Aeng_2012%2Cy%3Aeng_2012%2Cthe%3Aeng_2012&year_start=1900&year_end=2008&corpus=en&smoothing=0"
    expect = ("en", ["x:eng_2012", "y:eng_2012", "the:eng_2012"], 1900, 2008)
    lab["check_request"](root + query, *expect)
    for wrong in (query.replace("the%", "not%"), query.replace("corpus=en", "corpus=es"),
                  query.replace("2008", "2009"), query + "&smoothing=0"):
        with pytest.raises(ValueError, match="request"):
            lab["check_request"](root + wrong, *expect)


def test_wrapping_is_canonical_utf8_lf_and_rejects_extra_javascript(lab):
    payload = dict(schema="language-lab/1", series=[dict(language="he", terms=["\u05d0", "\u05d1"], rows=[[2001, "0", None]])])
    blob = lab["render"](payload)
    assert blob.startswith(b"window.NGRAM_LAB_DATA = ")
    assert blob.endswith(b";\n") and b"\r" not in blob
    assert payload == lab["decode"](blob)
    for bad in (blob + b"alert(1)\n", blob.replace(b";\n", b";\r\n"), b"\xef\xbb\xbf"+blob):
        with pytest.raises(ValueError):
            lab["decode"](bad)


def test_source_pin_rejects_coordinated_projection_and_record_changes(lab, monkeypatch):
    root = BUILDER.parents[1]
    payload = lab["decode"]((root / lab["OUTPUT"]).read_bytes())
    current = next(s for s in payload["series"] if s["corpus"] == "zh" and s["edition"] == "current")
    witness = root / lab["SOURCES"]
    raw = witness.read_bytes()
    digest = current["source"]["raw_sha256"]
    assert digest.encode() in raw
    altered = raw.replace(digest.encode(), b"0" * 64)
    current["source"]["raw_sha256"] = "0" * 64
    assert json.loads(altered)["cases"] != json.loads(raw)["cases"]
    read = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: altered if p == witness else read(p))
    with pytest.raises(ValueError, match="Current source digest mismatch"):
        sources, anchors = lab["public_metadata"](root)
        lab["validate"](payload, sources, anchors)


def run_offline_check(command):
    result = subprocess.run(command, cwd=BUILDER.parents[1], capture_output=True,
                            encoding="utf8", errors="replace", timeout=60)
    assert result.returncode == 0, f"{command!r}\n{result.stdout}{result.stderr}"
    return result.stdout


@pytest.mark.parametrize("script", ["build_language_lab.py", "build_lab_counts.py", "build_english_example.py",
                                    "build_seasons.py", "build_topics.py", "build_topic_variants.py"])
def test_published_lab_checks_without_raw_archives(script):
    run_offline_check([sys.executable, str(BUILDER.parent / script), "--check"])


def test_lab_javascript_numerical_suites():
    node = shutil.which("node")
    if node is None:
        pytest.skip("The standalone lab numerical suites require a local installation of Node.js")
    version = run_offline_check([node, "--version"]).strip()
    match = re.fullmatch(r"v([0-9]+)\.[0-9]+\.[0-9]+(?:[-+][\w.-]+)?", version)
    assert match is not None, f"Unrecognized Node.js version: {version!r}"
    if int(match[1]) < 18:
        pytest.skip(f"The lab's node --test runner requires Node.js 18 or later. Found {version}")
    run_offline_check([node, "--test", "tests/english_example.test.cjs", "tests/language_lab.test.cjs",
                       "tests/season_ranks.test.cjs", "tests/studio.test.cjs",
                       "tests/topic_variants.test.cjs"])
