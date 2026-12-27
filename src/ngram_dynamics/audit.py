"""Offline comparison and count inference from independently supplied data."""

import argparse
import csv
import json
from pathlib import Path

from . import compare_editions, rank_confidence


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ngram-audit", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compare = commands.add_parser("compare", help="Compare two verified literal-word archives")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    compare.add_argument("--terms", nargs=2, required=True)
    compare.add_argument("--split-year", required=True, type=int, help="First held-out calendar year")
    compare.add_argument("--start-year", type=int)
    compare.add_argument("--endpoint", type=int)
    infer = commands.add_parser("infer", help="Simultaneous rank sets for a multinomial count panel")
    infer.add_argument("csv", type=Path)
    infer.add_argument("--sampling", choices=["iid_multinomial"], required=True,
                       help="Affirm independent trials with mutually exclusive categories within years")
    infer.add_argument("--alpha", type=float, default=.05)
    support = commands.add_parser("date-support", help="Audit terminal dates across verified editions")
    support.add_argument("archives", type=Path, nargs="+")
    support.add_argument("--terms", nargs=2, required=True)
    support.add_argument("--start-year", required=True, type=int)
    support.add_argument("--endpoint", required=True, type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            result = compare_editions(args.before, args.after, terms=args.terms, split_year=args.split_year,
                                      start_year=args.start_year, endpoint=args.endpoint)
        elif args.command == "date-support":
            from .turning_years import archive_support

            result = archive_support(args.archives, args.terms, args.start_year, args.endpoint)
        else:
            with args.csv.open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source, strict=True)
                if sorted(reader.fieldnames or []) != ["count", "variant", "year"]:
                    raise ValueError("Expected exactly year, variant and count")
                result = rank_confidence(reader, sampling=args.sampling, alpha=args.alpha)
        print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    except ModuleNotFoundError as exc:
        if exc.name != "scipy":
            raise
        parser.exit(2, "Install the ngram-dynamics[inference] extra for count inference.\n")
    except (ValueError, csv.Error, OSError) as exc:
        parser.exit(2, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
