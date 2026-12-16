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
import urllib.parse
from dataclasses import asdict, dataclass

from .transport import Transport

VERSION = "1.0.1"
ENDPOINT = "https://books.google.com/ngrams/json"
COLUMNS = ("key", "channel", "expression", "label", "corpus", "year",
           "status", "fraction", "per_billion", "response_sha256")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_phrase(text):
    if not isinstance(text, str) or not text or text != text.strip():
        return False
    tokens = re.split("[ -]", text)
    return (1 <= len(tokens) <= 7 and len(text) <= 160 and
            all(word and all(c.isalnum() for c in word) for word in tokens) and
            len(text.replace("-", " - ").split()) <= 7)


@dataclass(frozen=True)
class Query:
    key: str
    channel: str
    expression: str
    label: str


def queries(*, terms=(), families=()):
    """Keep input case and literal spaces. An x+y family has four distinct searches."""
    check(not isinstance(terms, str) and not isinstance(families, str), "Use lists of terms and families")
    out = []
    for term in terms:
        if isinstance(term, str) and term.startswith("[") and term.endswith("]"):
            label = term[1:-1]
            surface = label.replace(" - ", "-")
            check(" - " in label and valid_phrase(surface) and surface.replace("-", " - ") == label,
                  "Use [x - y] with one space on either side of the hyphen")
            out.append(Query(term, "term", term, label))
            continue
        check(valid_phrase(term), f"Expected plain words separated by single spaces or hyphens: {term!r}")
        label = term.replace("-", " - ")
        out.append(Query(term, "term", "[" + label + "]" if "-" in term else term, label))
    for key in families:
        parts = key.split("+")
        check(len(parts) == 2 and all(p.isalnum() for p in parts) and len(key) <= 160,
              f"Expected two unspaced components joined by +: {key!r}")
        x, y = parts
        out.extend([Query(key, "closed", x+y, x+y),
                    Query(key, "hyphen", "["+x+" - "+y+"]", x+" - "+y),
                    Query(key, "open", x+" "+y, x+" "+y),
                    Query(key, "bracket", "["+x+"-"+y+"]", x+"-"+y)])
    check(out and len(out) == len(set(out)), "Supply at least one query and avoid duplicate input keys")
    return out


def options(corpus, first, last, control, size):
    check(isinstance(corpus, str) and re.fullmatch("[a-z]{2}(?:-[A-Za-z]+)?", corpus),
          "Use a current Viewer corpus ID, without an archive suffix")
    check(type(first) is int and type(last) is int and 1800 <= first <= last <= 2022, "Invalid calendar")
    check(isinstance(control, str) and control.isalnum(), "Supply a one-word positive control")
    check(type(size) is int and 1 <= size <= 10, "Choose 1 to 10 queries per batch")


def plan(requests, corpus, first, last, control, batch_size):
    options(corpus, first, last, control, batch_size)
    # Do not double-request a spelling shared by multiple family keys.
    targets = list(dict.fromkeys((q.expression, q.label) for q in requests if q.expression != control))
    check(len({label for _, label in targets}) == len(targets), "Ambiguous response labels")
    for i in range(0, max(1, len(targets)), batch_size):
        group = targets[i:i+batch_size] + [(control, control)]
        params = dict(content=",".join(x for x, _ in group), year_start=first,
                      year_end=last, corpus=corpus, smoothing=0)
        uri = ENDPOINT + "?" + urllib.parse.urlencode(params)
        check(len(uri) <= 1900, "Shorten the batch or terms to keep the query URL below 1,901 bytes")
        yield uri, [label for _, label in group]


def decode(blob, labels, first=1800, last=2022):
    """Validate an unsmoothed Viewer payload by label, never by row order."""
    result = {}
    data = json.loads(blob)
    check(isinstance(data, list), "Expected an array of returned series")
    for obj in data:
        check(isinstance(obj, dict) and obj.get("type") == "NGRAM" and not obj.get("parent"),
              "Unexpected expression or subseries")
        label, values = obj.get("ngram"), obj.get("timeseries")
        check(label in labels and label not in result, f"Duplicate or unmapped Viewer label {label!r}")
        check(isinstance(values, list) and len(values) == last-first+1, "Incomplete annual series")
        check(all(type(v) in (int, float) and 0 <= v <= 1 and math.isfinite(v) for v in values),
              "Invalid frequency")
        result[label] = values
    return result


def render(config, payloads):
    qs = queries(terms=config["terms"], families=config["families"])
    first, last, control = config["start_year"], config["end_year"], config["control"]
    corpus = config["corpus"]
    check(config["smoothing"] == 0 and config["units"] == "fraction_by_query_order", "Invalid scale")
    lookup, refs, sentinel = {}, {}, None
    batches = plan(qs, corpus, first, last, control, config["batch_size"])
    for (uri, labels), (rec, blob) in zip(batches, payloads, strict=True):
        check(uri == rec["url"] and digest(blob) == rec["sha256"], "URL or response digest mismatch")
        values = decode(blob, labels, first, last)
        check(control in values and any(values[control]), "Missing or flat positive control")
        if sentinel is not None:
            check(values[control] == sentinel, "Control changed between batches. Use one fresh snapshot.")
        sentinel = values[control]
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
        report.writerow(base + (["unavailable", "", ""] if seq is None else
                        ["returned" if any(seq) else "flat_return", sum(x > 0 for x in seq),
                         math.fsum(seq)/len(seq)]))
        for year in range(first, last+1):
            value = seq[year-first] if seq is not None else None
            status = "unavailable" if value is None else "returned_zero" if value == 0 else "positive"
            writer.writerow(base + [year, status, "" if value is None else value,
                                    "" if value is None else value*1e9, refs[q.label]])
    return ({"annual.csv": annual.getvalue().encode(), "series.csv": summary.getvalue().encode()},
            dict(channels=len(qs), returned=returned, unavailable=len(qs)-returned,
                 years=last-first+1, rows=len(qs)*(last-first+1)))


def verify(directory):
    """Offline replay. No network or cache is required after a run has been exported."""
    directory = Path(directory)
    meta = json.loads((directory/"manifest.json").read_bytes())
    check(meta["schema"] == "usage-frequency/viewer/1" and meta["version"] in ("1.0.0", VERSION),
          "Unknown schema or operator release")
    log = (directory/"requests.jsonl").read_bytes()
    check(digest(log) == meta["sha256"]["requests.jsonl"], "Request ledger changed")
    def payloads():
        for line in log.splitlines():
            record = json.loads(line)
            key = record["sha256"]
            check(re.fullmatch("[a-f0-9]{64}", key), "Invalid blob ID")
            yield record, (directory/"raw"/(key+".json")).read_bytes()
    files, counts = render(meta["config"], payloads())
    for name, data in files.items():
        check((directory/name).read_bytes() == data and digest(data) == meta["sha256"][name],
              f"Reconstruction failed for {name}")
    check(counts == meta["counts"], "Manifest totals differ")
    return counts


def default_cache():
    return Path(os.environ.get("USAGE_FREQUENCY_CACHE",
                Path(os.environ.get("LOCALAPPDATA", Path.home()/".cache"))/"usage-frequency"/"v1"))


def fetch(output, *, terms=(), families=(), start_year=1800, end_year=2022, corpus="en",
          control=None, batch_size=8, cache=None, offline=False, refresh=False,
          delay=2.1, timeout=25, retries=2, transport=None):
    """Fetch case-sensitive annual fractions. A failed run never publishes a partial directory."""
    check(not isinstance(terms, str) and not isinstance(families, str), "Use sequences of strings")
    terms, families = list(terms), list(families)
    target = Path(output).resolve()
    if target.exists():
        raise FileExistsError(f"Output already exists: {target}")
    if control is None:
        check(corpus in ("en", "en-US", "en-GB", "en-fiction"), "Specify a control in the corpus language")
        control = "the"
    # Unknown corpus selectors can silently return the default English data.
    check(corpus in ("en", "en-US", "en-GB", "en-fiction", "fr", "de", "es", "it",
                     "ru", "iw", "zh"), "Use a supported current Viewer corpus code")
    cfg = dict(terms=terms, families=families, start_year=start_year, end_year=end_year,
               corpus=corpus, control=control, batch_size=batch_size, smoothing=0,
               units="fraction_by_query_order")
    batches = list(plan(queries(terms=terms, families=families), corpus, start_year,
                        end_year, control, batch_size))
    client = transport if transport is not None else Transport(
        Path(cache) if cache else default_cache(), offline=offline, refresh=refresh,
        delay=delay, timeout=timeout, retries=retries)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".usage-") as temp:
        stage = Path(temp)/"run"
        (stage/"raw").mkdir(parents=True)
        ledger = []
        def payloads():
            for uri, _ in batches:
                blob, record = client.get(uri)
                check(digest(blob) == record["sha256"], "Bad transport digest")
                (stage/"raw"/(record["sha256"]+".json")).write_bytes(blob)
                ledger.append(record)
                yield record, blob
        files, counts = render(cfg, payloads())
        files["requests.jsonl"] = "".join(json.dumps(r, sort_keys=True)+"\n" for r in ledger).encode()
        for name, data in files.items():
            (stage/name).write_bytes(data)
        meta = dict(schema="usage-frequency/viewer/1", version=VERSION, config=cfg,
                    counts=counts, sha256={k:digest(v) for k,v in files.items()})
        (stage/"manifest.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False)+"\n",
                                           encoding="utf8", newline="\n")
        verify(stage)
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)
    return counts
