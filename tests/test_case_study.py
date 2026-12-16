"""Reproduce the published example without contacting the Viewer."""
import csv
from pathlib import Path

from ngram_dynamics import analyze, diagnose


def test_three_reversals_have_different_membership_flux():
    path = Path(__file__).resolve().parents[1] / "examples" / "overcorrection.csv"
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 30
    for k in (3, 1):
        result = analyze(rows, endpoint=1964, top_k=k)
        group, = result["groups"]
        changes = diagnose(result)["groups"][0]["leader_changes"]
        assert changes["changes"] == 3
        assert changes["comparable_annual_transitions"] == 9
        assert [t["to_year"] for t in group["transitions"] if t["positions"][0]["changed"]] == [
            1957, 1959, 1960
        ]
        assert group["measures"]["flux"]["mean"] == (0 if k == 3 else 1/3)
        assert group["years"][4]["ranks"][0]["variant"] == "over-correction"
        assert group["years"][5]["ranks"][0]["variant"] == "overcorrection"
