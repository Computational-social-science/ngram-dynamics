"""Offline external controls. Only aggregate counts leave the data directory."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile


BROWN_SHA256 = "9b275f9b3b95d7bd66ccfb7cd259f445a13bbe5d1f4107aba09fd3e8364bafa6"
BROWN_URL = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/brown.zip"
UD_ROOT = "https://raw.githubusercontent.com/UniversalDependencies"
TREEBANKS = {
    "en": ("English-EWT", "en_ewt", "the", "toward", "towards"),
    "fr": ("French-GSD", "fr_gsd", "le", "clé", "clef"),
    "de": ("German-GSD", "de_gsd", "der", "Straße", "Strasse"),
    "es": ("Spanish-AnCora", "es_ancora", "el", "solo", "sólo"),
    "it": ("Italian-ISDT", "it_isdt", "il", "computer", "calcolatore"),
    "ru": ("Russian-SynTagRus", "ru_syntagrus", "и", "компьютер", "ЭВМ"),
    "zh": ("Chinese-GSD", "zh_gsd", "的", "电脑", "计算机"),
    "he": ("Hebrew-HTB", "he_htb", "של", "טלוויזיה", "טלויזיה"),
}


def resources():
    yield "brown.zip", BROWN_URL
    for lang, (name, code, *_) in TREEBANKS.items():
        yield lang + ".conllu", f"{UD_ROOT}/UD_{name}/r2.16/{code}-ud-test.conllu"


def brown(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != BROWN_SHA256:
        raise ValueError("Unexpected Brown corpus digest")
    terms = ("toward", "towards", "color", "colour")
    counts, texts = Counter(), Counter()
    with zipfile.ZipFile(path) as archive:
        files = [f for f in archive.namelist() if re.fullmatch("brown/c[a-z][0-9]{2}", f)]
        if len(files) != 500:
            raise ValueError("Unexpected Brown corpus sample count")
        for file in files:
            tokens = [item.rsplit("/", 1)[0] for item in archive.read(file).decode("latin1").split()]
            local = Counter(t for t in tokens if t in terms)
            counts.update(local)
            texts.update(local.keys())
    return dict(samples=len(files), tokens={t: counts[t] for t in terms}, texts={t: texts[t] for t in terms})


def ud(data, lang):
    _, _, control, a, b = TREEBANKS[lang]
    forms = {t: Counter() for t in (control, a, b)}
    skipped = tokens = 0
    for line in data.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != 10:
            raise ValueError("Malformed CoNLL-U row")
        if not cells[0].isdecimal():
            skipped += 1
            continue
        tokens += 1
        if cells[1] in forms:
            forms[cells[1]][cells[3]] += 1
    if not forms[control]:
        raise ValueError(f"Missing control in {lang}")
    return dict(words=tokens, excluded_rows=skipped, control=control, upos=forms,
                candidates_attested=sum(bool(forms[t]) for t in (a, b)))


def run(data):
    report = {}
    for filename, url in resources():
        path = data / filename
        raw = path.read_bytes()
        measurement = brown(path) if filename == "brown.zip" else ud(raw, path.stem)
        report[path.stem] = dict(url=url, sha256=hashlib.sha256(raw).hexdigest(), **measurement)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--list-urls", action="store_true", help="Print the public fixture URLs only")
    args = parser.parse_args()
    print(json.dumps(dict(resources()) if args.list_urls else run(args.directory), indent=2, ensure_ascii=False))
