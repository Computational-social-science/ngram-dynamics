"""Compare Temporal Rank Dynamics (TRD) from annual frequencies."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from . import OPERATOR_ABBREVIATION, OPERATOR_NAME, __version__, analyze, common_support, diagnose, fit_trend
from .sources import analyze_csv, csv_records, read_roster, require_comparable


def _identity_options(parser):
    parser.add_argument("--roster", type=Path, help="JSON candidate groups for CSV or pinned counts")
    parser.add_argument("--normalization", choices=("NFC", "none"),
                        help="Check for canonically equivalent identities (NFC by default) or keep distinct raw keys")


def turning_main(argv=None):
    """Standalone CSV operator. No Viewer archive or package metadata required."""
    from . import turning_years

    parser = argparse.ArgumentParser(prog="turning-years", description=turning_years.__doc__)
    parser.add_argument("input", type=Path, help="group,year,variant,frequency CSV")
    parser.add_argument("--start-year", required=True, type=int)
    parser.add_argument("--endpoint", required=True, type=int)
    parser.add_argument("--version", action="version", version="turning-years 1.0.0")
    _identity_options(parser)
    args = parser.parse_args(argv)
    try:
        raw = args.input.read_bytes()
        records = csv_records(StringIO(raw.decode("utf-8-sig"), newline=""))
        report = turning_years(records, start_year=args.start_year, endpoint=args.endpoint,
                               roster=read_roster(args.roster), normalization=args.normalization or "NFC")
        report["input_sha256"] = sha256(raw).hexdigest()
        print(json.dumps(report, allow_nan=False))
    except (ValueError, csv.Error, OSError) as exc:
        parser.exit(2, f"{exc}\n")
    return 0


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version",
                        version=f"{OPERATOR_NAME} ({OPERATOR_ABBREVIATION}) {__version__}")
    parser.add_argument("input", type=Path, help="Annual frequency CSV, Viewer directory or pinned v3 manifest")
    viewer = parser.add_mutually_exclusive_group()
    viewer.add_argument("--viewer-terms", nargs="+", help="Declared literal terms from a verified Viewer archive")
    viewer.add_argument("--viewer-roster", type=Path, help="JSON groups of original keys in a verified Viewer archive")
    viewer.add_argument("--viewer-family", help="One x+y family in an exported usage-frequency Viewer run (dynamics)")
    viewer.add_argument("--v3", action="store_true", help="Read local v3 shards using the input manifest and --roster")
    _identity_options(parser)
    parser.add_argument("--release", help="Declared immutable release label for --v3")
    parser.add_argument("--shard-dir", type=Path, help="Base directory for --v3 shards")
    parser.add_argument("--totals-dir", type=Path, help="Base directory for --v3 yearly totals")
    parser.add_argument("--sources", type=Path, help="Bind a guide CSV to a matching entry in sources.json")
    parser.add_argument("--sources-sha256", help="Expected SHA-256 of the exact --sources file")
    parser.add_argument("--strict-capture-hours", type=float, metavar="HOURS",
                        help="Require uniform cache mode, control > 0 in-window and a bounded Viewer capture span")
    parser.add_argument("--require-common-denominator", action="store_true",
                        help="Stop unless every group has a verified common annual count denominator")
    parser.add_argument("--common-support", choices=("full_order", "leader"),
                        help="Compare leader changes only on adjacent years shared by all groups")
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
    parser.add_argument("--corpus", help="Source corpus for --v3 or CSV input with --log-floor")
    parser.add_argument("--alpha", type=float, help="BY false discovery rate for trend (default 0.05)")
    return parser


def _validate_trend(args):
    if any(v is not None for v in (args.top_k, args.lags, args.stride, args.c)):
        raise ValueError("--top-k, --lags, --stride and --c require --method dynamics")
    for name in ("diagnostics", "compare_zeros", "log_floor", "pair", "no_pairs", "rank_evidence",
                 "viewer_terms", "viewer_family", "viewer_roster", "v3", "sources", "roster",
                 "normalization", "require_common_denominator", "common_support"):
        if getattr(args, name):
            raise ValueError(f"--{name.replace('_', '-')} requires --method dynamics")
    if args.relative_error is not None:
        raise ValueError("--relative-error requires --method dynamics")


def _validate_source(args, viewer):
    if args.sources_sha256 is not None and args.sources is None:
        raise ValueError("--sources-sha256 requires --sources")
    if args.sources is not None and (viewer or args.v3):
        raise ValueError("--sources requires CSV input")
    if viewer and (args.roster is not None or args.normalization is not None):
        raise ValueError("Use --viewer-roster with the normalization policy in the archive")
    if not viewer and args.strict_capture_hours is not None:
        raise ValueError("--strict-capture-hours requires a Viewer archive")
    if args.v3:
        if args.roster is None or not args.release or not args.corpus or args.start_year is None:
            raise ValueError("--v3 requires --roster, --corpus, --release and --start-year")
        return
    if any(x is not None for x in (args.release, args.shard_dir, args.totals_dir)):
        raise ValueError("--release, --shard-dir and --totals-dir require --v3")
    if args.corpus is not None and (not args.log_floor or viewer):
        raise ValueError("--corpus requires CSV input with --log-floor or --v3")
    if args.log_floor and not viewer and (args.corpus is None or not args.corpus.strip()):
        raise ValueError("CSV input with --log-floor requires a single source --corpus")


def _input_report(args, viewer, options):
    if viewer:
        from .viewer import _analyze_viewer, _verify

        snapshot = _verify(args.input)
        terms = read_roster(args.viewer_roster) if args.viewer_roster else args.viewer_terms
        report = _analyze_viewer(snapshot, family=args.viewer_family, terms=terms,
                                 strict_capture_hours=args.strict_capture_hours, **options)
        return report, snapshot
    roster = read_roster(args.roster)
    options.update(roster=roster, normalization=args.normalization or "NFC")
    if args.v3:
        from .counts import analyze_v3

        report = analyze_v3(args.input, corpus=args.corpus, release=args.release,
                            shard_dir=args.shard_dir, totals_dir=args.totals_dir, **options)
        return report, report["count_source"]["manifest_sha256"]
    if args.log_floor and args.sources is None:
        data = args.input.read_bytes()
        with StringIO(data.decode("utf-8-sig"), newline="") as stream:
            return analyze(csv_records(stream), **options), sha256(data).hexdigest()
    report = analyze_csv(args.input, sources=args.sources, sources_sha256=args.sources_sha256, **options)
    source = report.get("csv_source", {})
    if source and args.corpus is not None and args.corpus != source["corpus"]:
        raise ValueError("--corpus differs from the CSV source")
    return report, source.get("csv_sha256")


def _log_floor(args, report, snapshot, viewer):
    from .floor import FloorScope, _calibrate_viewer, calibrate_report

    calendar = dict(start_year=report["start_year"], endpoint=report["endpoint"])
    if viewer:
        source = report["viewer_source"]
        scope = FloorScope(source["corpus"], source["manifest_sha256"], **calendar)
        return _calibrate_viewer(snapshot, scope=scope).as_dict()
    scope = FloorScope(args.corpus, snapshot, **calendar)
    return calibrate_report(report, scope=scope).as_dict()


def _run(args):
    viewer = any(x is not None for x in (args.viewer_terms, args.viewer_family, args.viewer_roster))
    window = dict(endpoint=args.endpoint, start_year=args.start_year)
    if args.method == "trend":
        _validate_trend(args)
        _validate_source(args, viewer)
        with args.input.open(encoding="utf-8-sig", newline="") as stream:
            return fit_trend(csv_records(stream), **window, alpha=.05 if args.alpha is None else args.alpha)
    if args.alpha is not None:
        raise ValueError("--alpha requires --method trend")
    _validate_source(args, viewer)
    options = dict(pairs="none" if args.no_pairs else (args.pair or "all"),
                   rank_evidence=args.rank_evidence or args.common_support == "leader",
                   relative_error=args.relative_error, top_k=args.top_k,
                   lags=(1,) if args.lags is None else args.lags, stride=1 if args.stride is None else args.stride,
                   c=.5 if args.c is None else args.c, **window)
    report, snapshot = _input_report(args, viewer, options)
    if args.require_common_denominator:
        require_comparable(report)
    if args.common_support:
        report["common_support"] = common_support(report, scope=args.common_support)
    if args.diagnostics:
        report["diagnostics"] = diagnose(report)
    if args.compare_zeros:
        from .observed import compare_zeros

        report["zero_comparison"] = compare_zeros(report)
    if args.log_floor:
        report["log_floor"] = _log_floor(args, report, snapshot, viewer)
    return report


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        print(json.dumps(_run(args), ensure_ascii=True, allow_nan=False))
    except (OSError, csv.Error, ValueError) as error:
        parser.exit(2, f"{error}\n")
    except ModuleNotFoundError as error:
        if args.method != "trend" or error.name not in {"numpy", "scipy", "statsmodels"}:
            raise
        parser.exit(2, "The trend method requires the ngram-dynamics[trend] dependencies.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
