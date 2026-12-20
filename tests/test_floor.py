import json
from dataclasses import replace
from decimal import Decimal, localcontext
from hashlib import sha256

import pytest
import usage_frequency

from temporal_rank import __main__ as cli
from temporal_rank.__main__ import main
from temporal_rank.floor import FloorScope, calibrate_floor, calibrate_viewer
from temporal_rank.viewer import analyze_viewer


SCOPE = FloorScope("test-corpus", "test-snapshot", 2000, 2001)


def test_exact_floor_with_long_mantissa_and_narrow_ambient_context():
    with localcontext(prec=3, Emin=-5, Emax=5):
        calibration = calibrate_floor(
            [None, "0.00", "1E-12", "1.234567891234567891234567891234567891E-5000"],
            scope=SCOPE,
        )
        assert calibration.as_dict() == dict(
            scope=dict(corpus="test-corpus", snapshot="test-snapshot", start_year=2000, endpoint=2001),
            panel="supplied_annual_fractions", status="calibrated",
            min_positive="1.234567891234567891234567891234567891E-5000",
            epsilon="6.172839456172839456172839456172839455E-5001",
            coverage=dict(missing=1, zero=1, positive=2),
        )
        assert calibration.log_input("0", scope=SCOPE) == calibration.epsilon
        assert calibration.log_input("1E-12", scope=SCOPE) == Decimal("1E-12")
        assert calibration.log_input(calibration.min_positive, scope=SCOPE) == calibration.min_positive
        assert calibration.log_input("", scope=SCOPE) is None
        assert calibration.log_input(None, scope=SCOPE) is None
        assert calibration.epsilon.ln().is_finite()


@pytest.mark.parametrize("values", [[None, ""], [0, "0.000"], [None, 0]])
def test_no_positive_observation_abstains(values):
    calibration = calibrate_floor(values, scope=SCOPE)
    assert calibration.min_positive is None and calibration.epsilon is None
    assert calibration.as_dict()["status"] == "no_positive_observation"
    assert calibration.log_input(None, scope=SCOPE) is None
    assert calibration.log_input(0, scope=SCOPE) is None
    with pytest.raises(ValueError, match="lacks a frozen calibration minimum"):
        calibration.log_input("1E-12", scope=SCOPE)


@pytest.mark.parametrize("wrong", ["NaN", "-1", "1.001", "invalid", True])
def test_invalid_fractions_rejected_in_both_paths(wrong):
    with pytest.raises(ValueError):
        calibrate_floor([wrong], scope=SCOPE)
    with pytest.raises(ValueError):
        calibrate_floor(["1E-12"], scope=SCOPE).log_input(wrong, scope=SCOPE)


def test_scope_and_frozen_minimum_are_enforced():
    calibration = calibrate_floor(["1E-12"], scope=SCOPE)
    for scope in [replace(SCOPE, corpus="other"), replace(SCOPE, snapshot="other"),
                  replace(SCOPE, endpoint=2002), replace(SCOPE, start_year=1999)]:
        with pytest.raises(ValueError, match="differs from the calibration scope"):
            calibration.log_input(0, scope=scope)
    with pytest.raises(ValueError, match="below or lacks a frozen calibration minimum"):
        calibration.log_input("1E-13", scope=SCOPE)


def test_opt_in_csv_calibration_uses_multiple_groups_and_report_window(tmp_path, capsys):
    path = tmp_path / "annual.csv"
    path.write_text(
        "group,year,variant,frequency\n"
        "example,1999,A,1E-30\n"
        "example,2000,A,0\n"
        "example,2000,B,.2\n"
        "example,2001,A,.3\n"
        "example,2002,A,1E-50\n"
        "other,2000,D,1E-13\n",
        encoding="utf-8",
    )
    args = [str(path), "--start-year", "2000", "--endpoint", "2001", "--diagnostics", "--compare-zeros"]
    assert main(args) == 0
    original = json.loads(capsys.readouterr().out)
    assert main([*args, "--log-floor", "--corpus", "test-corpus"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report.pop("log_floor") == dict(
        scope=dict(
            corpus="test-corpus", snapshot=sha256(path.read_bytes()).hexdigest(), start_year=2000, endpoint=2001,
        ),
        panel="supplied_report_panel", status="calibrated", min_positive="1E-13", epsilon="5E-14",
        coverage=dict(missing=2, zero=1, positive=3),
    )
    assert report == original


@pytest.mark.parametrize(("params", "message"), [
    (["--log-floor"], "requires a single source --corpus"),
    (["--log-floor", "--corpus", "en", "--method", "trend"], "requires --method dynamics"),
    (["--corpus", "en"], "requires CSV input with --log-floor"),
])
def test_cli_rejects_unsupported_options(params, message, capsys):
    with pytest.raises(SystemExit) as error:
        main(["unused", "--endpoint", "2000", *params])
    assert error.value.code == 2
    assert message in capsys.readouterr().err


def test_viewer_calibrates_full_queried_panel_and_leaves_family_report_intact(exported_run, capsys, monkeypatch):
    real_verify = usage_frequency.verify
    verified_directories = []

    def counting_verify(directory):
        verified_directories.append(directory)
        return real_verify(directory)

    monkeypatch.setattr(usage_frequency, "verify", counting_verify)
    args = [str(exported_run), "--viewer-family", "film+maker", "--start-year", "2001", "--endpoint", "2001"]
    assert main(args) == 0
    original = json.loads(capsys.readouterr().out)
    assert verified_directories == [exported_run]
    assert main([*args, "--log-floor"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert verified_directories == [exported_run] * 2
    floor = report.pop("log_floor")
    assert report == original
    assert floor == dict(
        scope=dict(corpus="en", snapshot=original["viewer_source"]["manifest_sha256"], start_year=2001, endpoint=2001),
        panel="verified_viewer_queried_panel", status="calibrated", min_positive="1E-40", epsilon="5E-41",
        coverage=dict(missing=1, zero=0, positive=6),
    )
    assert analyze_viewer(exported_run, family="film+maker", start_year=2001, endpoint=2001) == original
    assert calibrate_viewer(exported_run, scope=FloorScope(**floor["scope"])).as_dict() == floor
    assert verified_directories == [exported_run] * 4
    with pytest.raises(ValueError, match="differs from the log floor calibration scope"):
        calibrate_viewer(exported_run, scope=FloorScope("en", "wrong-snapshot", 2001, 2001))
    with pytest.raises(ValueError, match="outside the verified Viewer calendar"):
        calibrate_viewer(
            exported_run, scope=FloorScope("en", floor["scope"]["snapshot"], 1999, 2001),
        )


@pytest.mark.parametrize("ledger", ["annual.csv", "requests.jsonl"])
def test_viewer_combined_cli_rejects_corrupted_archive(exported_run, capsys, ledger):
    path = exported_run / ledger
    path.write_bytes(path.read_bytes() + b"trailing data\n")
    with pytest.raises(SystemExit) as error:
        main([str(exported_run), "--viewer-family", "film+maker", "--endpoint", "2001", "--log-floor"])
    output = capsys.readouterr()
    assert error.value.code == 2
    assert output.out == ""
    assert "Cannot verify usage-frequency Viewer run" in output.err


def test_viewer_combined_cli_uses_one_snapshot_if_ledger_changes_after_analysis(exported_run, capsys, monkeypatch):
    real_diagnose = cli.diagnose

    def diagnose_and_change_ledger(report):
        diagnostics = real_diagnose(report)
        (exported_run / "annual.csv").write_bytes(b"interrupted rewrite\n")
        return diagnostics

    monkeypatch.setattr(cli, "diagnose", diagnose_and_change_ledger)
    assert main([str(exported_run), "--viewer-family", "film+maker", "--start-year", "2001",
                 "--endpoint", "2001", "--diagnostics", "--log-floor"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["log_floor"]["min_positive"] == "1E-40"
    assert report["log_floor"]["scope"]["snapshot"] == report["viewer_source"]["manifest_sha256"]
    with pytest.raises(ValueError, match="Cannot verify usage-frequency Viewer run"):
        calibrate_viewer(exported_run, scope=FloorScope(**report["log_floor"]["scope"]))
