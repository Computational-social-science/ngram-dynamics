from decimal import Decimal

from ngram_dynamics import analyze, analyze_viewer, calibrate_viewer, diagnose, verify
from temporal_rank.floor import FloorScope


def test_convenience_api_replays_and_analyzes_synthetic_viewer_archive(exported_run):
    assert verify(exported_run)["years"] == 3
    report = analyze_viewer(exported_run, family="over+correction", endpoint=2002)
    scope = FloorScope("en", report["viewer_source"]["manifest_sha256"], 2000, 2002)
    calibration = calibrate_viewer(exported_run, scope=scope)
    assert calibration.epsilon == Decimal("5E-41")
    assert calibration.log_input("0", scope=scope) == Decimal("5E-41")
    assert calibration.log_input("1E-40", scope=scope) == Decimal("1E-40")
    assert diagnose(report)["groups"][0]["endpoint"]["status"] == "ranked"

    records = [
        dict(group="fixture", year=2002, variant="alpha", frequency="0.02"),
        dict(group="fixture", year=2002, variant="beta", frequency="0.01"),
    ]
    ranked = analyze(records, endpoint=2002)["groups"][0]["years"][0]["ranks"]
    assert [row["variant"] for row in ranked] == ["alpha", "beta"]
