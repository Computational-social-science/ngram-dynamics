"""Offline exact-key lookup over pinned Google Books v3 compact exports."""
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
import zlib

START_YEAR, END_YEAR = 1800, 2022


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonduplicated_object(items):
    obj = dict(items)
    require(len(obj) == len(items), "Duplicate JSON field in manifest")
    return obj


def parse_compact(line, *, total=False):
    """Return a key and a mapping of year to (matches, volumes)."""
    key, *cells = line.rstrip(b"\r\n").split(b"\t")
    # Provider total files may have a trailing tab.
    if total and cells and not cells[-1]:
        cells.pop()
    require(cells, "Compact row has no year cells")
    require(key.strip() == b"" if total else key != b"", "Unexpected compact row key")
    observations = {}
    for cell in cells:
        fields = cell.split(b",")
        require(len(fields) == 3 + total and all(field.isdigit() for field in fields),
                "Malformed compact year cell")
        year, count, *_, volumes = map(int, fields)
        require(year <= 9999 and year not in observations and 0 <= volumes <= count,
                "Invalid year, repeated year or impossible volume count")
        observations[year] = count, volumes
    return key.decode("utf-8"), observations


def key_order(key):
    require(isinstance(key, str) and key != "" and all(key.split(" ")) and
            not any(character.isspace() and character != " " for character in key),
            f"Invalid exact n-gram: {key!r}")
    return len(key.split(" "))


def pin(value, length, name):
    require(isinstance(value, str) and re.fullmatch(rf"[0-9a-fA-F]{{{length}}}", value),
            f"Invalid {name} digest")
    return value.lower()


def target_set(args):
    targets = list(args.target or [])
    source_sha256 = None
    if args.targets_file is not None:
        target_bytes = args.targets_file.read_bytes()
        source_sha256 = hashlib.sha256(target_bytes).hexdigest()
        content = target_bytes.decode("utf-8-sig")
        targets.extend(line.removesuffix("\r") for line in content.split("\n") if line not in ("", "\r"))
    require(targets and len(set(targets)) == len(targets), "Provide distinct target strings")
    return {key: key_order(key) for key in targets}, source_sha256


def local_file(directory, name):
    require(isinstance(name, str) and name.strip() and "\x00" not in name, "Invalid local filename")
    path = Path(name)
    require(not path.is_absolute() and not path.drive, f"Manifest filename must be relative: {name}")
    return (directory / path).resolve()


def manifest_data(path, shard_dir, totals_dir, requested_orders, *, source=None):
    raw = path.read_bytes()
    entries = json.loads(raw, object_pairs_hook=nonduplicated_object)
    require(isinstance(entries, list) and entries, "Manifest must be a nonempty array of shard records")
    shard_map, totals_map = defaultdict(list), {}
    used = set()
    for entry in entries:
        require(isinstance(entry, dict), "Invalid shard manifest record")
        for key, value in (source or {}).items():
            require(key not in entry or entry[key] == value, f"Conflicting manifest {key} declaration")
        order = entry.get("order")
        require(type(order) is int and order >= 1, "Manifest order must be a positive integer")
        if order not in requested_orders:
            continue
        shard = local_file(shard_dir, entry.get("file"))
        require(shard not in used, f"Repeated shard: {entry['file']}")
        used.add(shard)
        digest = {name: pin(entry[name], length, name)
                  for name, length in (("sha256", 64), ("md5", 32)) if name in entry}
        require(digest, f"Missing shard digest: {entry['file']}")
        size = entry.get("size")
        require(size is None or type(size) is int and size > 0, "Invalid compressed byte count")
        totals_file = entry.get("total_file", f"totalcounts-{order}.txt")
        total = local_file(totals_dir, totals_file), pin(entry.get("total_sha256"), 64, "total_sha256")
        require(totals_map.setdefault(order, total) == total, f"Inconsistent totals for order {order}")
        shard_map[order].append((shard, {
            "file": entry["file"], "digest_pins": digest, "pinned_size": size,
            **{field: entry[field] for field in ("url", "generation") if field in entry},
        }))
    require(set(shard_map) == requested_orders, "Some targets have no supplied shard and totals")
    require(len({path for path, _ in totals_map.values()}) == len(totals_map),
            "Different orders must provide separate total files")
    return shard_map, totals_map, hashlib.sha256(raw).hexdigest()


class DigestReader:
    """Hash the compressed bytes consumed by the gzip stream."""
    def __init__(self, source, check_md5):
        self.source = source
        self.digests = {"sha256": hashlib.sha256()}
        if check_md5:
            self.digests["md5"] = hashlib.md5(usedforsecurity=False)
        self.size = 0

    def read(self, n=-1):
        data = self.source.read(n)
        self.size += len(data)
        for digest in self.digests.values():
            digest.update(data)
        return data


def scan(path, metadata, target_keys, found, timeout):
    """Scan all rows and retain exact matches, then validate compressed digests."""
    encoded_keys = {key.encode("utf-8") for key in target_keys}
    started = time.monotonic()
    pins = metadata["digest_pins"]
    line_count = 0
    with path.open("rb") as source:
        compressed = DigestReader(source, check_md5="md5" in pins)
        try:
            with gzip.GzipFile(fileobj=compressed, mode="rb") as stream:
                for line_count, line in enumerate(stream, 1):
                    split = line.find(b"\t")
                    key_bytes = line[:split] if split >= 0 else line.rstrip(b"\r\n")
                    if key_bytes in encoded_keys:
                        key, yearly = parse_compact(line)
                        require(key not in found, f"Duplicate raw n-gram row: {key!r}")
                        found[key] = (
                            yearly, {"file": metadata["file"], "line": line_count,
                                     "row_sha256": hashlib.sha256(line).hexdigest()}
                        )
                    if line_count % 100_000 == 0 and time.monotonic() - started > timeout:
                        raise TimeoutError(f"Shard scan exceeded {timeout} s: {path.name}")
        except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
            raise ValueError(f"Invalid gzip shard: {path.name}") from exc
    if time.monotonic() - started > timeout:
        raise TimeoutError(f"Shard scan exceeded {timeout} s: {path.name}")
    actual = {name: digest.hexdigest() for name, digest in compressed.digests.items()}
    require(compressed.size > 0 and line_count > 0, f"Empty shard: {path.name}")
    require(metadata["pinned_size"] in (None, compressed.size), f"Shard size mismatch: {path.name}")
    require(all(actual[name] == expected for name, expected in pins.items()),
            f"Shard digest mismatch: {path.name}")
    return {**metadata, "size": compressed.size, "digests": actual, "scanned_rows": line_count}


def yearly_rows(key, order, entry, totals, years, *, include_rates=True):
    recorded = entry[0] if entry else {}
    for year, (count, volumes) in recorded.items():
        require(year in totals and 0 <= count <= totals[year][0] and totals[year][0] > 0,
                f"Invalid order-specific denominator for {key!r} in {year}")
        require(volumes <= totals[year][1],
                f"Target exceeds total volume count for {key!r} in {year}")
    first, last = min(totals), max(totals)
    for year in years:
        denominator = totals[year][0] if year in totals else None
        count, volumes = recorded.get(year, (None, None))
        if not first <= year <= last:
            status = "outside_release"
        elif not entry:
            status = "unobserved_key"
        elif count is None:
            status = "unreported"
        else:
            status = "reported_zero" if count == 0 else "positive"
        row = {
            "ngram": key, "order": order, "year": year, "status": status, "match_count": count,
            "volume_count": volumes, "order_total": denominator,
        }
        if include_rates:
            row["per_billion"] = count * 1_000_000_000 / denominator if count is not None else None
        yield row


def read_pinned(manifest, targets, *, years, shard_dir=None, totals_dir=None,
                timeout_seconds=300, source=None, include_rates=True):
    """Read exact target rows once and return their pinned integer evidence."""
    directory = manifest.resolve().parent
    order_keys = defaultdict(list)
    for key, order in targets.items():
        order_keys[order].append(key)
    shards, totals, manifest_sha = manifest_data(
        manifest, shard_dir or directory, totals_dir or directory, set(order_keys), source=source
    )
    artifact = dict(manifest_sha256=manifest_sha, targets=targets, orders={}, records={}, rows=[])
    for order, keys in sorted(order_keys.items()):
        total_file, total_pin = totals[order]
        total_raw = total_file.read_bytes()
        require(hashlib.sha256(total_raw).hexdigest() == total_pin, f"Totals digest mismatch: {total_file.name}")
        _, order_totals = parse_compact(total_raw, total=True)
        found = {}
        scanned = [scan(path, meta, keys, found, timeout_seconds) for path, meta in shards[order]]
        artifact["orders"][str(order)] = {
            "totals_file": total_file.name, "totals_sha256": total_pin,
            "first_total_year": min(order_totals), "last_total_year": max(order_totals), "shards": scanned,
        }
        for key in keys:
            entry = found.get(key)
            artifact["records"][key] = entry[1] if entry else None
            artifact["rows"].extend(yearly_rows(key, order, entry, order_totals, years, include_rates=include_rates))
    return artifact


def run(args):
    """Execute an offline v3 batch and write a new JSON evidence artifact."""
    require(0 <= args.start_year <= args.end_year <= 9999, "Invalid year interval")
    require(0 < args.timeout_seconds <= 86_400, "Timeout must be in (0, 86400] seconds")
    require(not args.output.exists(), f"Output already exists: {args.output}")
    require(args.corpus.strip() and args.release.strip(), "Corpus and release labels are required")
    targets, targets_file_sha256 = target_set(args)
    data = read_pinned(args.manifest, targets, years=range(args.start_year, args.end_year + 1),
                       shard_dir=args.shard_dir, totals_dir=args.totals_dir,
                       timeout_seconds=args.timeout_seconds)
    artifact = {
        "schema": 1, "backend": "google_books_v3_compact", "corpus": args.corpus,
        "release": args.release, "scope": "exact targets within the supplied pinned shards",
        "manifest_sha256": data["manifest_sha256"], "targets_file_sha256": targets_file_sha256,
        "targets": targets, "years": [args.start_year, args.end_year],
        "orders": data["orders"], "records": data["records"], "rows": data["rows"],
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(artifact, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    return 0


def configure(subparsers):
    parser = subparsers.add_parser("v3", help="Extract exact annual counts from pinned local v3 shards")
    parser.add_argument("--manifest", required=True, type=Path,
                        help="JSON array with order, file, shard SHA256 or MD5, and total_sha256")
    parser.add_argument("--shard-dir", type=Path, help="Shard base directory (defaults to manifest directory)")
    parser.add_argument("--totals-dir", type=Path, help="Totals base directory (defaults to manifest directory)")
    parser.add_argument("--corpus", required=True, help="Declared corpus identifier")
    parser.add_argument("--release", required=True, help="Declared immutable release identifier")
    parser.add_argument("--target", action="append", help="Exact key, repeat to supply a batch")
    parser.add_argument("--targets-file", type=Path, help="UTF-8 newline-delimited exact target keys")
    parser.add_argument("--start-year", type=int, default=START_YEAR)
    parser.add_argument("--end-year", type=int, default=END_YEAR)
    parser.add_argument("--timeout-seconds", type=float, default=300, help="Time limit per compressed shard")
    parser.add_argument("--output", type=Path, required=True, help="New JSON evidence file")
    parser.set_defaults(func=run)
