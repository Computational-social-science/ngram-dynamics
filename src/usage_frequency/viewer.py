"""Google Books Ngram Viewer, with auditable query modes and immutable run directories."""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import tempfile
import unicodedata
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Context, Decimal, InvalidOperation, MIN_EMIN, localcontext

from .profiles import CORPUS_LANGUAGES, EDITIONS, Profile, control_label, from_config
from .transport import Transport, _reject_constant, _unique_object

VERSION = "1.1.0"
_LEGACY_DECIMAL = "1.0.2"
ENDPOINT = "https://books.google.com/ngrams/json"
CORPORA = tuple(CORPUS_LANGUAGES)
COLUMNS = ("key", "channel", "expression", "label", "corpus", "year",
           "status", "fraction", "per_billion", "response_sha256")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_phrase(text, profile=None):
    if not isinstance(text, str) or not text or text != text.strip():
        return False
    tokens = re.split("[ -]", text)
    return (1 <= len(tokens) <= 7 and len(text) <= 160 and
            all(profile.valid_word(word) if profile else word.isalnum() for word in tokens) and
            len(text.replace("-", " - ").split()) <= 7)


@dataclass(frozen=True)
class Query:
    key: str
    channel: str
    expression: str
    label: str


def _check_new_labels(requests, profile):
    # Combining two separately normalized strings can change their NFC form.
    # Reject this before acquisition. Legacy archives retain their literal wire labels.
    if profile.normalization == "NFC":
        check(all(unicodedata.is_normalized("NFC", q.label) for q in requests),
              "A derived family label is not NFC. Use NFC literal terms or select normalization='none'.")
    check(len({q.label for q in requests}) == len(requests), "Two input queries map to the same Viewer label")


def queries(*, terms=(), families=(), profile=None, _replay=False):
    """Keep input case and literal spaces. An x+y family has four distinct searches."""
    check(not isinstance(terms, str) and not isinstance(families, str), "Use lists of terms and families")
    out = []
    for raw in terms:
        term = profile.term(raw) if profile else raw
        if isinstance(term, str) and term.startswith("[") and term.endswith("]"):
            label = term[1:-1]
            surface = label.replace(" - ", "-")
            check(" - " in label and valid_phrase(surface, profile) and surface.replace("-", " - ") == label,
                  "Use [x - y] with one space on either side of the hyphen")
            out.append(Query(raw, "term", term, label))
            continue
        check(valid_phrase(term, profile), f"Expected plain words separated by single spaces or hyphens: {term!r}")
        label = term.replace("-", " - ")
        out.append(Query(raw, "term", "[" + label + "]" if "-" in term else term, label))
    if profile:
        check(len({q.label for q in out}) == len(out), "Two input terms map to the same Viewer label")
        check(not families or profile.language == "en", "Use explicit literal terms outside the English family template")
    for key in families:
        check(isinstance(key, str), f"Expected a string family key: {key!r}")
        parts = key.split("+")
        check(len(parts) == 2 and all(p.isalnum() for p in parts) and len(key) <= 160,
              f"Expected two unspaced components joined by +: {key!r}")
        x, y = parts
        out.extend([Query(key, "closed", x+y, x+y),
                    Query(key, "hyphen", "["+x+" - "+y+"]", x+" - "+y),
                    Query(key, "open", x+" "+y, x+" "+y),
                    Query(key, "bracket", "["+x+"-"+y+"]", x+"-"+y)])
    if profile and not _replay:
        _check_new_labels(out, profile)
    check(out and len(out) == len(set(out)), "Supply at least one query and avoid duplicate input keys")
    return out


def literal_queries(*, terms, profile=None):
    """Build exact term queries and require the same literal labels in Viewer responses."""
    check(not isinstance(terms, str), "Use a list of terms")
    out = []
    for term in terms:
        check(isinstance(term, str) and len(term) <= 160, "Expected a literal term of up to 160 characters")
        surface = term.replace(" - ", "-")
        if profile and profile.language == "he":
            surface = surface.replace("־", "-")
        check(valid_phrase(surface, profile), "Expected literal words separated by single spaces or hyphens")
        expression = f"[{term}]" if "-" in term else term
        out.append(Query(term, "term", expression, term))
    check(out and len({unicodedata.normalize("NFC", q.label) for q in out}) == len(out),
          "Supply at least one query and distinct literal labels")
    return out


def _edition_queries(config, *, replay=True):
    profile = from_config(config)
    qs = queries(terms=config["terms"], families=config["families"], profile=profile, _replay=replay)
    corpus = config["corpus"]
    if corpus in EDITIONS:
        check(profile is not None and not config["families"] and all(profile.valid_word(q.expression) for q in qs),
              "Archived editions require --profile and literal single words")
        suffix = ":" + EDITIONS[corpus][1]
        return [Query(q.key, q.channel, q.expression + suffix, q.label + suffix) for q in qs]
    return qs


def options(corpus, first, last, control, size, *, profile=None):
    check(corpus in CORPORA, "Use a supported Viewer corpus code")
    check(type(first) is int and type(last) is int and 1800 <= first <= last <= 2022, "Invalid calendar")
    if profile is not None:
        profile.validate(corpus)
    label = control_label(control, profile)
    if corpus in EDITIONS:
        check(last <= EDITIONS[corpus][2], f"Requested year beyond {corpus} coverage")
    check(type(size) is int and 1 <= size <= 10, "Choose 1 to 10 queries per batch")
    return label


def plan(requests, corpus, first, last, control, batch_size, *, profile=None):
    control = options(corpus, first, last, control, batch_size, profile=profile)
    if corpus in EDITIONS:
        corpus, tag, _ = EDITIONS[corpus]
        control = f"{control}:{tag}"
        check(all(q.label.endswith(":" + tag) for q in requests), "Missing explicit edition tag")
    # Do not double-request a spelling shared by multiple family keys.
    pairs = list(dict.fromkeys((q.expression, q.label) for q in requests))
    pairs = list(dict.fromkeys([*pairs, (control, control)]))
    check(len({label for _, label in pairs}) == len({expr for expr, _ in pairs}) == len(pairs),
          "Ambiguous request expressions or response labels")
    targets = [pair for pair in pairs if pair != (control, control)]
    for i in range(0, max(1, len(targets)), batch_size):
        group = targets[i:i+batch_size] + [(control, control)]
        params = dict(content=",".join(x for x, _ in group), year_start=first,
                      year_end=last, corpus=corpus, smoothing=0)
        uri = ENDPOINT + "?" + urllib.parse.urlencode(params)
        check(len(uri) <= 1900, "Shorten the batch or terms to keep the query URL below 1,901 bytes")
        yield uri, [label for _, label in group]


def decode(blob, labels, first=1800, last=2022, *, exact=False):
    """Validate an unsmoothed Viewer payload by label, never by row order."""
    check(type(first) is int and type(last) is int and 1800 <= first <= last <= 2022, "Invalid calendar")
    result = {}
    try:
        data = json.loads(blob, parse_float=Decimal, parse_constant=_reject_constant,
                          object_pairs_hook=_unique_object)
    except InvalidOperation as exc:
        raise ValueError("Invalid frequency") from exc
    check(isinstance(data, list), "Expected an array of returned series")
    for obj in data:
        check(isinstance(obj, dict) and obj.get("type") == "NGRAM" and not obj.get("parent"),
              "Unexpected expression or subseries")
        label, values = obj.get("ngram"), obj.get("timeseries")
        check(isinstance(label, str) and label in labels and label not in result,
              f"Duplicate or unmapped Viewer label {label!r}")
        check(isinstance(values, list) and len(values) == last-first+1, "Incomplete annual series")
        check(all(type(v) in (int, Decimal) and 0 <= v <= 1 for v in values),
              "Invalid frequency")
        result[label] = values if exact else [decimal_output(v) for v in values]
    return result


def validate_batch(blob, labels, first, last, control, sentinel, *, exact=True, control_zeros=None):
    values = decode(blob, labels, first, last, exact=True)
    control_values = values.get(control)
    if not exact:
        # Early manifests checked their controls in the same float encoding
        # they used for the annual ledger.
        values = {label: [float(v) if isinstance(v, Decimal) else v for v in seq]
                  for label, seq in values.items()}
    check(control in values and any(values[control]), "Missing or flat positive control")
    check(sentinel is None or values[control] == sentinel, "Control changed between batches. Use one fresh snapshot.")
    if control_zeros is not None:
        control_zeros.update(first + i for i, value in enumerate(control_values) if value == 0)
    return values


def check_request(record):
    try:
        stamp = datetime.fromisoformat(record["utc"])
        cached, attempts = record["cached"], record["attempts"]
        valid = (stamp.utcoffset() is not None and type(cached) is bool and type(attempts) is int
                 and (attempts == 0 if cached else attempts >= 1))
    except (TypeError, ValueError, KeyError):
        valid = False
    check(valid, "Invalid request metadata")


def decimal_output(value):
    # Retain historical numeric spelling when it already preserves the value.
    if isinstance(value, Decimal) and Decimal(str(float(value))) == value:
        return float(value)
    return value


def annual_fields(value):
    if value is None:
        return "", ""
    published = decimal_output(value)
    if isinstance(value, Decimal) and value:
        sign, digits, exponent = value.as_tuple()
        scaled = Decimal((sign, digits, exponent + 9))
        if isinstance(published, Decimal) or Decimal(str(published * 1e9)) != scaled:
            return published, scaled
    return published, published * 1e9


def render(config, payloads, *, acquisition=None):
    qs = _edition_queries(config)
    first, last, control = config["start_year"], config["end_year"], config["control"]
    corpus = config["corpus"]
    check(type(config["smoothing"]) is int and config["smoothing"] == 0
          and config["units"] == "fraction_by_query_order", "Invalid scale")
    encoding = config.get("fraction_encoding")
    check(encoding in (None, "decimal"), "Unknown fraction encoding")
    exact = encoding == "decimal"
    control_zeros = acquisition["zero_control_years"] if acquisition is not None else None
    lookup, refs, sentinel = {}, {}, None
    batches = plan(qs, corpus, first, last, control, config["batch_size"], profile=from_config(config))
    for (uri, labels), (rec, blob) in zip(batches, payloads, strict=True):
        check(uri == rec["url"] and digest(blob) == rec["sha256"], "URL or response digest mismatch")
        check_request(rec)
        values = validate_batch(blob, labels, first, last, labels[-1], sentinel,
                                exact=exact, control_zeros=control_zeros)
        sentinel = values[labels[-1]]
        if acquisition is not None:
            stamp = datetime.fromisoformat(rec["utc"]).astimezone(timezone.utc)
            source = (uri, stamp.isoformat(), rec["sha256"])
            acquisition["source_requests"].append(source)
            fingerprint = digest(json.dumps(source, separators=(",", ":")).encode("ascii"))
            # Every registered label belongs to this request, including omissions
            # in the payload and the control repeated across batches.
            for label in labels:
                acquisition["response_sources_by_label"].setdefault(label, []).append(fingerprint)
            acquisition["utc_start"] = min(acquisition.get("utc_start", stamp), stamp)
            acquisition["utc_end"] = max(acquisition.get("utc_end", stamp), stamp)
            acquisition["cached_batches" if rec["cached"] else "fresh_batches"] += 1
        for label in labels:
            lookup[label] = values.get(label)
            refs[label] = rec["sha256"]
    annual = io.StringIO()
    writer = csv.writer(annual, lineterminator="\n")
    writer.writerow(COLUMNS)
    summary = io.StringIO()
    report = csv.writer(summary, lineterminator="\n")
    report.writerow([*COLUMNS[:5], "availability", "positive_years", "mean_fraction"])
    returned = 0
    for q in qs:
        base = [q.key, q.channel, q.expression, q.label, corpus]
        seq = lookup[q.label]
        if seq is not None:
            returned += 1
        if seq is None:
            report.writerow(base + ["unavailable", "", ""])
        else:
            if exact:
                with localcontext(Context(prec=34, Emin=MIN_EMIN)):
                    mean = sum(seq, Decimal(0)) / len(seq)
            else:
                mean = math.fsum(seq) / len(seq)
            report.writerow(base + ["returned" if any(seq) else "flat_return", sum(x > 0 for x in seq), mean])
        for year in range(first, last+1):
            value = seq[year-first] if seq is not None else None
            status = "unavailable" if value is None else "returned_zero" if value == 0 else "positive"
            fraction, scaled = annual_fields(value)
            writer.writerow(base + [year, status, fraction, scaled, refs[q.label]])
    return ({"annual.csv": annual.getvalue().encode(), "series.csv": summary.getvalue().encode()},
            dict(channels=len(qs), returned=returned, unavailable=len(qs)-returned,
                 years=last-first+1, rows=len(qs)*(last-first+1)))


class VerificationCounts(dict):
    """Verified archive counts with separate in-memory acquisition evidence."""

    def __init__(self, counts, acquisition):
        super().__init__(counts)
        self.acquisition = acquisition


def verify(directory):
    """Offline replay. No network or cache is required after a run has been exported."""
    directory = Path(directory)
    meta = json.loads((directory/"manifest.json").read_bytes(), object_pairs_hook=_unique_object,
                      parse_constant=_reject_constant)
    check(isinstance(meta, dict) and meta.get("schema") == "usage-frequency/viewer/1"
          and meta.get("version") in ("1.0.0", "1.0.1", _LEGACY_DECIMAL, VERSION),
          "Unknown schema or operator release")
    config = meta.get("config")
    check(isinstance(config, dict) and isinstance(config.get("terms"), list)
          and isinstance(config.get("families"), list)
          and {"start_year", "end_year", "corpus", "control", "batch_size", "smoothing", "units"} <= config.keys(),
          "Invalid Viewer configuration")
    check(("profile" in config) == (meta["version"] == VERSION), "Profile does not match the archive version")
    exact = meta["version"] in (_LEGACY_DECIMAL, VERSION)
    check(config.get("fraction_encoding") == ("decimal" if exact else None),
          "Frequency encoding does not match the operator release")
    checksums = meta.get("sha256")
    check(isinstance(checksums, dict) and {"annual.csv", "series.csv", "requests.jsonl"} <= checksums.keys(),
          "Missing Viewer checksums")
    log = (directory/"requests.jsonl").read_bytes()
    check(digest(log) == checksums["requests.jsonl"], "Request ledger changed")
    def payloads():
        for line in log.splitlines():
            record = json.loads(line, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
            check(isinstance(record, dict) and "url" in record and isinstance(record.get("sha256"), str),
                  "Invalid request metadata")
            key = record["sha256"]
            check(re.fullmatch("[a-f0-9]{64}", key), "Invalid blob ID")
            yield record, (directory/"raw"/(key+".json")).read_bytes()
    acquisition = dict(cached_batches=0, fresh_batches=0, zero_control_years=set(),
                       source_requests=[], response_sources_by_label={})
    files, counts = render(config, payloads(), acquisition=acquisition)
    for name, data in files.items():
        check((directory/name).read_bytes() == data and digest(data) == checksums[name],
              f"Reconstruction failed for {name}")
    # JSON true and 1.0 compare equal to 1 in Python, but neither is an integer count.
    check(counts == meta.get("counts") and all(type(n) is int for n in meta["counts"].values()),
          "Manifest totals differ")
    acquisition.update(
        batch_count=acquisition["cached_batches"] + acquisition["fresh_batches"],
        mixed_cache=bool(acquisition["cached_batches"] and acquisition["fresh_batches"]),
        utc_start=acquisition["utc_start"].isoformat(),
        utc_end=acquisition["utc_end"].isoformat(),
        zero_control_years=sorted(acquisition["zero_control_years"]),
        requests_ledger_sha256=checksums["requests.jsonl"],
        source_requests_sha256=digest(json.dumps(sorted(acquisition.pop("source_requests")),
                                                 separators=(",", ":")).encode("ascii")),
    )
    return VerificationCounts(counts, acquisition)


def acquisition_diagnostics(directory):
    """Replay an archive once and return its batch and annual control evidence."""
    return verify(directory).acquisition


def default_cache():
    return Path(os.environ.get("USAGE_FREQUENCY_CACHE",
                Path(os.environ.get("LOCALAPPDATA", Path.home()/".cache"))/"usage-frequency"/"v1"))


def _select_control(corpus, profile, control):
    if profile is not None:
        check(isinstance(profile, Profile), "Expected a language Profile")
        profile.validate(corpus)
        return profile.control if control is None else control
    if control is not None:
        return control
    check(corpus in ("en", "en-US", "en-GB", "en-fiction"), "Specify a control in the corpus language")
    return "the"


def fetch(output, *, terms=(), families=(), start_year=1800, end_year=2022, corpus="en",
          control=None, batch_size=8, cache=None, offline=False, refresh=False,
          delay=2.1, timeout=25, retries=2, transport=None, profile=None):
    """Fetch case-sensitive annual fractions. A failed run never publishes a partial directory."""
    check(not isinstance(terms, str) and not isinstance(families, str), "Use sequences of strings")
    terms, families = list(terms), list(families)
    target = Path(output).resolve()
    if target.exists():
        raise FileExistsError(f"Output already exists: {target}")
    control = _select_control(corpus, profile, control)
    cfg = dict(terms=terms, families=families, start_year=start_year, end_year=end_year,
               corpus=corpus, control=control, batch_size=batch_size, smoothing=0,
               units="fraction_by_query_order", fraction_encoding="decimal")
    if profile:
        cfg["profile"] = profile.as_dict()
    batches = list(plan(_edition_queries(cfg, replay=False), corpus, start_year,
                        end_year, control, batch_size, profile=profile))
    client = transport if transport is not None else Transport(
        Path(cache) if cache else default_cache(), offline=offline, refresh=refresh,
        delay=delay, timeout=timeout, retries=retries)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".usage-") as temp:
        stage = Path(temp)/"run"
        (stage/"raw").mkdir(parents=True)
        ledger = []
        def payloads():
            sentinel = None
            for uri, labels in batches:
                def validate(blob, expected=labels):
                    nonlocal sentinel
                    sentinel = validate_batch(blob, expected, start_year, end_year, expected[-1], sentinel)[expected[-1]]

                if isinstance(client, Transport):
                    blob, record = client.get(uri, validate=validate)
                else:
                    blob, record = client.get(uri)
                check(digest(blob) == record["sha256"], "Bad transport digest")
                (stage/"raw"/(record["sha256"]+".json")).write_bytes(blob)
                ledger.append(record)
                yield record, blob
        files, counts = render(cfg, payloads())
        files["requests.jsonl"] = "".join(json.dumps(r, sort_keys=True)+"\n" for r in ledger).encode()
        for name, data in files.items():
            (stage/name).write_bytes(data)
        meta = dict(schema="usage-frequency/viewer/1", version=VERSION if profile else _LEGACY_DECIMAL, config=cfg,
                    counts=counts, sha256={k:digest(v) for k,v in files.items()})
        (stage/"manifest.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False)+"\n",
                                           encoding="utf8", newline="\n")
        verify(stage)
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)
    return counts
