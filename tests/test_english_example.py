"""Synthetic controls for the exact four-query English comparison export."""

import runpy
from pathlib import Path

import pytest


@pytest.fixture
def builder(monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    return runpy.run_path(str(scripts / "build_english_example.py"))


def test_prior_overlap_preserves_number_text(builder):
    fresh = [[1800, "0", "0.1", None, "0.001"], [1900, "1e-4", "0", ".2", "0.1"]]
    builder["check_overlap"](fresh, [[1900, "1e-4", "0", ".2", "0.1"]], "en")
    with pytest.raises(ValueError, match="Exact overlap"):
        builder["check_overlap"](fresh, [[1900, "0.0001", "0", ".2", "0.1"]], "en")


@pytest.mark.parametrize("corpus,start,end", [("en-US", 1800, 2022), ("en", 1900, 2022), ("en", 1800, 2021)])
def test_fresh_request_rejects_wrong_corpus_or_window(builder, corpus, start, end):
    expected = ("en", ["toward", "towards", "color", "colour", "the"], 1800, 2022)
    root = "https://books.google.com/ngrams/json?"
    query = "content=toward%2Ctowards%2Ccolor%2Ccolour%2Cthe&smoothing=0"
    url = root + query + f"&corpus={corpus}&year_start={start}&year_end={end}"
    with pytest.raises(ValueError, match="Viewer request"):
        builder["check_request"](url, *expected)


def test_csv_preserves_blank_zero_and_order(builder):
    payload = dict(series=[dict(corpus="en", rows=[[1800, "0", None, "1e-7", ".003"]])])
    assert builder["render_csv"](payload) == (
        b"group,year,variant,frequency\n"
        b"en,1800,toward,0\nen,1800,towards,\nen,1800,color,1e-7\nen,1800,colour,.003\n"
    )


def test_public_projection_rejects_valid_looking_tampering(builder, monkeypatch):
    payload = dict(schema="english-four/1", terms=["toward", "towards", "color", "colour"],
                   series=[dict(rows=[[1800, ".1", ".2", ".3", ".4"]])])
    raw = builder["render_js"](payload)
    monkeypatch.setitem(builder["decode"].__globals__, "JS_SHA256", builder["sha"](raw))
    assert builder["decode"](raw) == payload
    with pytest.raises(ValueError, match="digest"):
        builder["decode"](raw.replace(b'".1"', b'".2"'))
