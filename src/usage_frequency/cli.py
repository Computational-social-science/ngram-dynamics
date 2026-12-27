"""The usage-frequency command line."""
import argparse
import csv
import json
from pathlib import Path
import sys
from . import align, v3
from .viewer import fetch, verify, VERSION, default_cache


def acquire(args):
    terms = args.term or []
    families = args.family or []
    if args.input:
        with args.input.open(encoding="utf-8-sig", newline="") as file:
            if args.input.suffix.lower() == ".csv":
                rows = csv.DictReader(file, strict=True)
                names = rows.fieldnames or []
                keys = set(names).intersection({"family_id", "term"})
                if len(keys) != 1 or len(set(names)) != len(names):
                    raise ValueError("One of family_id or term must identify rows in the CSV")
                field = keys.pop()
                for r in rows:
                    if None in r or None in r.values() or not r[field]:
                        raise ValueError(f"Invalid field in row {rows.line_num}")
                    (families if field == "family_id" else terms).append(r[field])
            else:
                terms.extend(s.strip() for s in file if s.strip())
    from .profiles import language_profile

    if not args.profile and (args.normalization or args.hyphens):
        raise ValueError("--normalization and --hyphens require --profile")
    profile = language_profile(args.corpus, normalization=args.normalization or "NFC",
                               hyphens=args.hyphens or "literal") if args.profile else None
    return fetch(args.output, terms=terms, families=families, corpus=args.corpus, profile=profile,
                 start_year=args.start_year, end_year=args.end_year, control=args.control,
                 cache=args.cache, offline=args.offline, refresh=args.refresh,
                 batch_size=args.batch_size, delay=args.delay, timeout=args.timeout, retries=args.retries)


def _verification(args):
    counts = verify(args.directory)
    return dict(counts=counts, acquisition=counts.acquisition) if args.acquisition else counts


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["align"]:
        return align.main(argv[1:])
    parser = argparse.ArgumentParser(prog="usage-frequency", description="Retrieve and audit annual n-gram observations.")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(required=True)
    sub = commands.add_parser("fetch", help="Google Books Viewer annual fractions with local cache")
    sub.add_argument("--term", action="append", help="Case-sensitive term or [x - y]. Repeatable.")
    sub.add_argument("--family", action="append", help="Two components, e.g. film+maker. Repeatable.")
    sub.add_argument("--input", type=Path, help="CSV with family_id or term, or one plain term per line")
    sub.add_argument("--output", type=Path, required=True, help="New directory for results and provenance")
    sub.add_argument("--corpus", default="en")
    sub.add_argument("--start-year", type=int, default=1800)
    sub.add_argument("--end-year", type=int, default=2022)
    sub.add_argument("--profile", action="store_true", help="Use the corpus language control and literal term rules")
    sub.add_argument("--normalization", choices=("NFC", "none"), help="Unicode policy with --profile")
    sub.add_argument("--hyphens", choices=("ascii", "literal"), help="Map U+2010/U+2011 explicitly with ascii")
    sub.add_argument("--control", help="Override the profile control. Without a profile, supply one outside English.")
    sub.add_argument("--cache", type=Path, default=default_cache())
    mode = sub.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Read only verified cached responses")
    mode.add_argument("--refresh", action="store_true", help="Request a new snapshot")
    sub.add_argument("--batch-size", type=int, default=8)
    sub.add_argument("--delay", type=float, default=2.1)
    sub.add_argument("--timeout", type=float, default=25)
    sub.add_argument("--retries", type=int, default=2)
    sub.set_defaults(func=acquire)
    check = commands.add_parser("verify", help="Rebuild a Viewer result offline and compare all values")
    check.add_argument("directory", type=Path)
    check.add_argument("--acquisition", action="store_true",
                       help="Include verified request timing, cache modes and years with a zero control")
    check.set_defaults(func=_verification)
    commands.add_parser("align", help="Align source-specific integer counts from CSV or JSONL")
    v3.configure(commands)
    args = parser.parse_args(argv)
    try:
        report = args.func(args)
        if isinstance(report, int):
            return report
        print(json.dumps(report, sort_keys=True))
        return 0
    except (ValueError, RuntimeError, OSError, TypeError, KeyError, csv.Error) as exc:
        parser.exit(2, f"usage-frequency: {exc}\n")
