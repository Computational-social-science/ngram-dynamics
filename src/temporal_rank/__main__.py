"""Compare Temporal Rank Dynamics (TRD) from annual frequencies."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from . import OPERATOR_ABBREVIATION, OPERATOR_NAME, __version__, analyze, diagnose, fit_trend


def _rows(reader):
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Incomplete or overlong CSV row at line {reader.line_num}")
        yield row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version",
                        version=f"{OPERATOR_NAME} ({OPERATOR_ABBREVIATION}) {__version__}")
    parser.add_argument("input", type=Path, help="Annual frequency CSV or, with --viewer-family, a Viewer run directory")
    viewer = parser.add_mutually_exclusive_group()
    viewer.add_argument("--viewer-terms", nargs="+", help="Declared literal terms from a verified Viewer archive")
    viewer.add_argument("--viewer-family", help="One x+y family in an exported usage-frequency Viewer run (dynamics)")
    parser.add_argument("--method", choices=("dynamics", "trend"), default="dynamics",
                        help="Observed rank dynamics (default) or a fitted local linear trend")
    parser.add_argument("--endpoint", type=int, required=True, help="Inclusive end of the annual calendar")
    parser.add_argument("--start-year", type=int, help="Inclusive start of the annual calendar")
    parser.add_argument("--top-k", type=int, help="Show the top k ranks of each complete list (dynamics)")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--no-pairs", action="store_true", help="Skip pair trajectories")
    scope.add_argument("--pair", action="append", nargs=3, metavar=("GROUP", "FIRST", "SECOND"),
                       help="Compute just this oriented pair (repeatable)")
    parser.add_argument("--rank-evidence", action="store_true",
                        help="Report separate order, leader, membership and log-ratio evidence")
    parser.add_argument("--relative-error", help="Independent relative perturbation in [0,1), implies --rank-evidence")
    parser.add_argument("--lags", nargs="+", type=int, help="Lags in sampling steps (dynamics, default 1)")
    parser.add_argument("--stride", type=int, help="Fixed year spacing (dynamics, default 1)")
    parser.add_argument("--c", help="Top fraction for success and inertia (dynamics, default 0.5)")
    parser.add_argument("--diagnostics", action="store_true", help="Include coverage and leader summaries (dynamics)")
    parser.add_argument("--compare-zeros", action="store_true",
                        help="Compare positive-only ordering with numeric ordering including returned zeros (dynamics)")
    parser.add_argument("--log-floor", action="store_true",
                        help="Export half the smallest positive in-window fraction for separate log inputs (dynamics)")
    parser.add_argument("--corpus", help="Single source corpus identifier for CSV input with --log-floor")
    parser.add_argument("--alpha", type=float, help="BY false discovery rate for trend (default 0.05)")
    args = parser.parse_args(argv)
    use_viewer = args.viewer_family is not None or args.viewer_terms is not None
    try:
        if args.method == "dynamics" and args.alpha is not None:
            raise ValueError("--alpha requires --method trend")
        if args.method == "trend":
            if any(v is not None for v in (args.top_k, args.lags, args.stride, args.c)):
                raise ValueError("--top-k, --lags, --stride and --c require --method dynamics")
            if args.diagnostics:
                raise ValueError("--diagnostics requires --method dynamics")
            if args.compare_zeros:
                raise ValueError("--compare-zeros requires --method dynamics")
            if args.log_floor:
                raise ValueError("--log-floor requires --method dynamics")
            if args.pair or args.no_pairs or args.rank_evidence or args.relative_error is not None or args.viewer_terms:
                raise ValueError("Pair, rank evidence and Viewer term options require --method dynamics")
            if args.viewer_family is not None:
                raise ValueError("--viewer-family requires --method dynamics")
        if args.corpus is not None and (not args.log_floor or use_viewer):
            raise ValueError("--corpus requires CSV input with --log-floor")
        if args.log_floor and not use_viewer and (args.corpus is None or not args.corpus.strip()):
            raise ValueError("CSV input with --log-floor requires a single source --corpus")

        window = dict(endpoint=args.endpoint, start_year=args.start_year)
        dynamics = dict(pairs="none" if args.no_pairs else (args.pair or "all"),
                        rank_evidence=args.rank_evidence, relative_error=args.relative_error, top_k=args.top_k,
                        lags=(1,) if args.lags is None else args.lags,
                        stride=1 if args.stride is None else args.stride, c=.5 if args.c is None else args.c)
        if use_viewer:
            from .viewer import _analyze_viewer, _verify

            viewer_snapshot = _verify(args.input)
            report = _analyze_viewer(viewer_snapshot, family=args.viewer_family, terms=args.viewer_terms,
                                     **window, **dynamics)
        else:
            if args.log_floor:
                data = args.input.read_bytes()
                snapshot = sha256(data).hexdigest()
                source = StringIO(data.decode("utf-8-sig"), newline="")
            else:
                source = args.input.open(encoding="utf-8-sig", newline="")
            with source as stream:
                reader = csv.DictReader(stream, strict=True)
                if reader.fieldnames is None or sorted(reader.fieldnames) != ["frequency", "group", "variant", "year"]:
                    raise ValueError("CSV header must contain group, year, variant and frequency exactly once")
                if args.method == "dynamics":
                    report = analyze(_rows(reader), **window, **dynamics)
                else:
                    report = fit_trend(_rows(reader), **window, alpha=.05 if args.alpha is None else args.alpha)
        if args.diagnostics:
            report["diagnostics"] = diagnose(report)
        if args.compare_zeros:
            from .observed import compare_zeros

            report["zero_comparison"] = compare_zeros(report)
        if args.log_floor:
            from .floor import FloorScope, _calibrate_viewer, calibrate_report

            calendar = dict(start_year=report["start_year"], endpoint=report["endpoint"])
            if use_viewer:
                provenance = report["viewer_source"]
                scope = FloorScope(provenance["corpus"], provenance["manifest_sha256"], **calendar)
                calibration = _calibrate_viewer(viewer_snapshot, scope=scope)
            else:
                scope = FloorScope(args.corpus, snapshot, **calendar)
                calibration = calibrate_report(report, scope=scope)
            report["log_floor"] = calibration.as_dict()
        print(json.dumps(report, ensure_ascii=True, allow_nan=False))
    except (OSError, csv.Error, ValueError) as error:
        parser.exit(2, f"{error}\n")
    except ModuleNotFoundError as error:
        if args.method != "trend" or error.name not in {"numpy", "scipy", "statsmodels"}:
            raise
        parser.exit(2, "The trend method requires the ngram-dynamics[trend] dependencies.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
