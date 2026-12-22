"""Run localized quickstarts against the installed distribution, offline."""

import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import sysconfig
import tempfile

from ngram_dynamics import verify
from usage_frequency.viewer import plan, queries

ROOT = Path(__file__).resolve().parents[1]
# language, corpus, control, start, two declared terms, archived leader changes
CASES = [
    ("en", "en", "the", 1900, "color", "colour", 0),
    ("zh-CN", "zh", "的", 1970, "电脑", "计算机", 3),
    ("fr", "fr", "le", 1900, "clé", "clef", 1),
    ("de", "de", "der", 1900, "Straße", "Strasse", 0),
    ("es", "es", "el", 1900, "solo", "sólo", 1),
    ("it", "it", "il", 1970, "computer", "calcolatore", 1),
    ("ru", "ru", "и", 1970, "компьютер", "ЭВМ", 1),
    ("he", "iw", "של", 1970, "טלוויזיה", "טלויזיה", 0),
]
ARCHIVED = ["en-US toward 123 2.717 3.725", "en-US color 123 18.913 9.721",
            "en-GB toward 0 0.106 0.523", "en-GB color 0 0.036 0.68"]


def cache_entry(cache, meta, raw):
    index = hashlib.sha256(meta["url"].encode("ascii")).hexdigest()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == meta["sha256"]
    (cache / "urls" / f"{index}.json").write_text(json.dumps(meta), encoding="utf8")
    (cache / "objects" / f"{digest}.json").write_bytes(raw)


def synthetic(cache, corpus, control, start, terms=(), families=()):
    # Fixed increasing levels supply no reversals. No empirical claim is tested here.
    for url, labels in plan(queries(terms=terms, families=families), corpus, start, 2022, control, 8):
        raw = json.dumps([dict(type="NGRAM", ngram=label, timeseries=[i / 100] * (2023-start))
                          for i, label in enumerate(labels, 1)]).encode()
        meta = dict(url=url, utc="2026-01-01T00:00:00Z", sha256=hashlib.sha256(raw).hexdigest())
        cache_entry(cache, meta, raw)


def populate(cache, snapshots):
    (cache / "urls").mkdir(parents=True)
    (cache / "objects").mkdir()
    if snapshots is None:
        for _, corpus, control, start, a, b, _ in CASES:
            synthetic(cache, corpus, control, start, [a, b])
        for corpus in ("en-US", "en-GB"):
            synthetic(cache, corpus, "the", 1900, ["toward", "towards", "color", "colour"])
        synthetic(cache, "en", "the", 2012, families=["over+correction"])
        return
    manifests = list(snapshots.rglob("manifest.json"))
    assert manifests, "No Viewer archives"
    for manifest in manifests:
        directory = manifest.parent
        verify(directory)
        for line in (directory / "requests.jsonl").read_text(encoding="utf8").splitlines():
            meta = json.loads(line)
            raw = (directory / "raw" / (meta["sha256"] + ".json")).read_bytes()
            cache_entry(cache, meta, raw)
    print("Verified archives", len(manifests))


def check(work, snapshots, published):
    installed = version("ngram-dynamics")
    if published:
        assert installed == published, (installed, published)
    cache = work / "cache"
    populate(cache, snapshots)
    env = dict(os.environ, USAGE_FREQUENCY_CACHE=str(cache), PYTHONUTF8="1", PIP_NO_INDEX="1",
               PATH=sysconfig.get_path("scripts") + os.pathsep + os.environ["PATH"])
    env.pop("PYTHONPATH", None)

    def execute(argv):
        run = subprocess.run(argv, cwd=folder, env=env, capture_output=True, encoding="utf-8", timeout=45)
        if run.returncode:
            raise RuntimeError(f"{lang} {argv[0]} {run.stderr[:700]}")
        return run.stdout.strip()

    for lang, corpus, control, start, a, b, switches in CASES:
        folder = work / lang
        folder.mkdir()
        content = (ROOT / "docs" / "i18n" / f"README.{lang}.md").read_text(encoding="utf8")
        blocks = re.findall(r"```(python|sh)\n(.*?)\n```", content, re.S)
        outputs, commands = [], 0
        for kind, source in blocks:
            if kind == "python":
                source = source.replace("fetch(folder, terms=", "fetch(folder, offline=True, terms=")
                assert source.count("fetch(") == source.count("offline=True")
                script = folder / "snippet.py"
                script.write_text(source, encoding="utf-8")
                outputs.append(execute([sys.executable, str(script)]))
                continue
            for line in source.splitlines():
                argv = shlex.split(line)
                assert argv[0] in ("python", "trd", "usage-frequency")
                if argv[:3] == ["python", "-m", "pip"]:
                    assert argv[3:] == ["install", "ngram-dynamics==" + (published or "0.2.1")]
                    continue
                if argv[0] == "python":
                    argv[0] = sys.executable
                if argv[:2] == ["usage-frequency", "fetch"]:
                    argv.append("--offline")
                result = execute(argv)
                commands += 1
                if "-c" in argv:
                    assert result == installed
                if argv[0] == "trd" and "--version" not in argv:
                    r = json.loads(result)
                    diag = r["diagnostics"]["groups"][0]["leader_changes"]
                    if "--compare-zeros" in argv:
                        counts = r["zero_comparison"]["groups"][0]["full_menu"]["counts"]
                        assert counts["include_returned_zero"]["comparable_adjacent_transitions"] == 2
                        assert diag["changes"] == diag["comparable_annual_transitions"] == 1
                    else:
                        assert diag["possible_annual_transitions"] == 10
        assert outputs[0] == "1 1" and outputs[1] == f"{switches if snapshots else 0} {2022-start}", outputs
        if lang in ("en", "zh-CN"):
            expected = ARCHIVED if snapshots else [
                f"{code} {term} 0 {ratio} {ratio}" for code in ("en-US", "en-GB")
                for term, ratio in (("toward", 0.5), ("color", 0.75))]
            assert outputs[2].splitlines() == expected, outputs[2]
        assert commands == (9 if lang == "en" else 6)
        print(installed, lang, commands, "CLI commands,", len(outputs), "Python examples OK", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", type=Path, help="December 2026 snapshots instead of synthetic data")
    parser.add_argument("--published", help="Require the installed PyPI version and matching guide pins")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        check(Path(temp), args.snapshots, args.published)
