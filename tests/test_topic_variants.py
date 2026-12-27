"""Offline controls for comparing exact labels across fixed Viewer queries."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_topic_variants as variants


def spec_for(name):
    return next(s for s in variants.specifications(variants.read_ledger(variants.LEDGER)) if s["variant"] == name)


def values(fraction="0.0040000"):
    return [fraction] * 53


def raw(labels, update=None):
    """Make a response with numeric JSON tokens, including trailing precision."""
    responses = {label: values() for label in labels}
    responses.update(update or {})
    return ("[" + ",".join('{"ngram":' + json.dumps(label) + ',"type":"NGRAM","timeseries":['
                           + ",".join(series) + "]}" for label, series in responses.items()) + "]").encode()


def original(spec):
    base = spec["baseline"]
    return {label: values() for label in [*base["terms"], base["control"]]}


def test_frozen_order_and_literal_hebrew_query():
    variants_list = list(variants.specifications(variants.read_ledger(variants.LEDGER)))
    assert [s["variant"] for s in variants_list] == ["ru-e", "zh-space", "he-space", "he-ascii", "he-tokens"]
    he = variants_list[-2]
    assert "בית-ספר" in he["terms"] and "[בית-ספר]" in he["request"]
    assert "%5B" in variants.query_url(he)


def test_absence_zero_and_alternate_are_distinct():
    s = spec_for("he-ascii")
    control = s["baseline"]["control"]
    other = "בית ספר"
    target = "בית-ספר"
    labels = [*s["unchanged"], control, other]
    result, excluded, comparison = variants.project(raw(labels), s, original(s), "a"*64)
    index = s["terms"].index(target) + 1
    assert result[0][index] is None and excluded == [other]
    assert comparison["excluded_overlap"] == []
    result, _, _ = variants.project(raw([*labels, target], {target: values("0")}), s, original(s), "a"*64)
    assert result[0][index] == "0"
    assert result[-1][index] == "0"


def test_actual_label_rounded_or_missing_control_abstains():
    s = spec_for("ru-e")
    control = s["baseline"]["control"]
    labels = [*s["terms"], control]
    base = original(s)
    b = s["unchanged"][0]
    with pytest.raises(ValueError, match="Baseline comparison"):
        variants.project(raw(labels, {b: values("0.00400000000000000001")}), s, base, "a"*64)
    with pytest.raises(ValueError, match="positive control"):
        variants.project(raw(s["terms"]), s, base, "a"*64)
    with pytest.raises(ValueError, match="positive control"):
        variants.project(raw(labels, {control: values()[:-1] + ["0"]}), s, base, "a"*64)
    with pytest.raises(ValueError, match="Baseline comparison"):
        variants.project(raw(labels, {control: values()[:-1] + ["0.0041"]}), s, base, "a"*64)
    with pytest.raises(ValueError, match="unmapped Viewer label"):
        variants.project(raw([*labels, "unknown"]), s, base, "a"*64)
    with pytest.raises(ValueError):
        variants.project(raw(labels, {control: values('"0.0040000"')}), s, base, "a"*64)


def test_old_excluded_compared_without_reassignment():
    s = spec_for("zh-space")
    control = s["baseline"]["control"]
    base = original(s)
    old_label = "独裁 制"
    base[old_label] = values()
    observed = ["0.0040"] * 52 + ["0.0010"]
    output, ignored, comparison = variants.project(raw([*s["terms"], control], {old_label: observed}),
                                                   s, base, "a"*64)
    assert output[-1][-1] == "0.0010"
    assert ignored == []
    assert comparison["excluded_overlap"] == [{"label": old_label, "changed_years": [2022]}]


def test_changed_archive_is_detected(tmp_path):
    s = spec_for("he-tokens")
    folder = tmp_path / s["variant"]
    folder.mkdir()
    base = s["baseline"]
    witnesses = {(base["theme"], base["corpus"]): (original(s), "a"*64)}
    blob = raw([*s["terms"], base["control"]])
    manifest = dict(url=variants.query_url(s), sha256=variants.sha(blob), utc="2026-12-27T00:00:00Z",
                    cached=False, attempts=1)
    (folder / "request.json").write_text(json.dumps(manifest), encoding="utf8")
    (folder / "response.json").write_bytes(blob)
    data = variants.replay(tmp_path, [s], witnesses)
    variants.verify_public(data, [s])
    assert "iw/society/he-tokens,1970,בית - ספר,0.0040000" in variants.render_csv(data).decode("utf8")
    (folder / "response.json").write_bytes(blob + b"\n")
    with pytest.raises(ValueError, match="response digest"):
        variants.replay(tmp_path, [s], witnesses)
