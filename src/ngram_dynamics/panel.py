"""Load and align literal pairs from verified Viewer editions."""

from pathlib import Path


def read_pairs(directory, pairs, start_year, endpoint):
    """Load one sealed archive. None requests adjacent terms in stored order."""
    from temporal_rank.revisions import _literal_map, _series
    from temporal_rank.viewer import _verify
    from usage_frequency.profiles import EDITIONS

    snapshot = _verify(Path(directory))
    config = snapshot.manifest["config"]
    if not config["start_year"] <= start_year < endpoint <= config["end_year"]:
        raise ValueError("Require two or more in-range years")
    if pairs is None:
        words = config["terms"]
        if len(words) % 2:
            raise ValueError("Adjacent pairing needs an even number of archive terms")
        pairs = list(zip(words[::2], words[1::2], strict=True))
    if not pairs:
        raise ValueError("Select at least one literal pair")
    words = set()
    seen = set()
    for pair in pairs:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or not all(isinstance(term, str) for term in pair)):
            raise ValueError("Require distinct literal pairs of the same n-gram order")
        labels = _literal_map(config, pair)
        identity = frozenset(labels.values())
        if pair[0].count(" ") != pair[1].count(" ") or identity in seen:
            raise ValueError("Require distinct literal pairs of the same n-gram order")
        words.update(pair)
        seen.add(identity)
    series = _series(snapshot, sorted(words))
    levels = {a + "/" + b: {y: (series[a][y], series[b][y])
                            for y in range(start_year, endpoint + 1)} for a, b in pairs}
    code = config["corpus"]
    meta = dict(corpus=code, collection=EDITIONS[code][0] if code in EDITIONS else code,
                control=config["control"], manifest_sha256=snapshot.manifest_sha)
    return meta, levels


def check_compatibility(archives):
    if len(archives) < 2 or len({a["corpus"] for a in archives}) != len(archives):
        raise ValueError("Require at least two distinct edition labels")
    if len({(a["collection"], a["control"]) for a in archives}) != 1:
        raise ValueError("Require the same collection and positive control")
