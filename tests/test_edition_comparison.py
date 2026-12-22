"""Fixed public query semantics with injected, synthetic responses."""

import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from ngram_dynamics import compare_editions, fetch, language_profile, verify
from ngram_dynamics.audit import main


class Stub:
    def __init__(self, values):
        self.values = values

    def get(self, url):
        query = parse_qs(urlsplit(url).query)
        first, last = int(query["year_start"][0]), int(query["year_end"][0])
        assert query["corpus"] == ["en-US"]
        payload = []
        for label in query["content"][0].split(","):
            scores = self.values.get(label.split(":")[0], [.1]*(last-first+1))
            if scores is not None:
                payload.append(dict(ngram=label, type="NGRAM", timeseries=scores))
        raw = json.dumps(payload).encode()
        return raw, dict(url=url, utc="2026-01-01T00:00:00Z", cached=False, attempts=1,
                         sha256=hashlib.sha256(raw).hexdigest())


def make(tmp_path, code, a, b):
    output = tmp_path / code
    fetch(output, terms=["toward", "towards"], start_year=2004, end_year=2008, corpus=code,
          transport=Stub({"toward": a, "towards": b}), profile=language_profile(code))
    return output


def test_edition_tags_calendar_and_holdout(tmp_path, capsys):
    old = make(tmp_path, "en-US-2012", [.2]*5, [.1]*5)
    new = make(tmp_path, "en-US-2019", [.22, .18, .1, .2, .3], [.11, .09, .2, .1, .1])
    assert "toward:eng_us_2012" in (old / "annual.csv").read_text()
    assert "the%3Aeng_us_2012" in (old / "requests.jsonl").read_text()
    r = compare_editions(old, new, terms=["toward", "towards"], split_year=2006)
    assert r["scope"] == "edition_contrast" and r["budget"] == "0.1"
    assert r["calibration"]["positive_cells"] == 4
    assert r["holdout"]["within_budget"] == 3
    assert r["holdout"]["disagreements"] == [2006]
    assert r["holdout"]["after_switches"] == [2007]
    assert main(["compare", str(old), str(new), "--terms", "toward", "towards", "--split-year", "2006"]) == 0
    assert json.loads(capsys.readouterr().out) == r
    with pytest.raises(ValueError, match="Identical"):
        compare_editions(old, old, terms=["toward", "towards"], split_year=2006)
    with pytest.raises(ValueError, match="common calendar"):
        compare_editions(old, new, terms=["toward", "towards"], split_year=2006, endpoint=2009)
    (old / "annual.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="verify"):
        compare_editions(old, new, terms=["toward", "towards"], split_year=2006)


def test_abstain_without_overlap(tmp_path):
    old = make(tmp_path, "en-US-2012", [0]*5, None)
    new = make(tmp_path, "en-US", [.2]*5, [.1]*5)
    r = compare_editions(old, new, terms=["toward", "towards"], split_year=2006)
    assert r["budget"] is None and r["holdout"]["fraction_within"] is None
    assert r["holdout"]["cell_states"] == {"missing": 3, "zero_transition": 3}
    assert not r["holdout"]["comparable_edges"]


@pytest.mark.parametrize("code,end", [("en-US-2012", 2009), ("en-GB-2019", 2020),
                                      ("en-2019", 2022), ("en-fiction-2012", 2022)])
def test_no_out_of_edition_padding(tmp_path, code, end):
    with pytest.raises(ValueError, match="coverage"):
        fetch(tmp_path/"run", terms=["word"], profile=language_profile(code), corpus=code,
              start_year=2008, end_year=end, transport=object())


def test_mismatched_collection_stop(tmp_path):
    old = make(tmp_path, "en-US-2012", [.2]*5, [.1]*5)
    class UK(Stub):
        def get(self, url):
            raw, meta = super().get(url.replace("en-GB", "en-US"))
            return raw, dict(meta, url=url)
    other = tmp_path / "gb"
    fetch(other, terms=["toward", "towards"], corpus="en-GB", start_year=2004, end_year=2008,
          transport=UK({}))
    assert verify(other)["years"] == 5
    with pytest.raises(ValueError, match="collection"):
        compare_editions(old, other, terms=["toward", "towards"], split_year=2006)
