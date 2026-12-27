"""Run localized quickstarts against the installed distribution, offline."""

import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shlex
import shutil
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


def check_supplement(guides, folder, argv, execute):
    # Each witness gives the exact terms, the leader in 1900, and the switch count.
    expected = {
        "en-US/color": (("color", "colour"), "color", 0),
        "en-GB/color": (("color", "colour"), "colour", 0),
        "en-fiction/color": (("color", "colour"), "color", 12),
        "en/toward": (("toward", "towards"), "towards", 7),
        "en-US/toward": (("toward", "towards"), "toward", 0),
        "en-GB/toward": (("toward", "towards"), "towards", 0),
    }
    csv_name = argv[1]
    data = guides / "data"
    supplement = json.loads((data / "sources.json").read_text(encoding="utf8"))["supplement"]
    contents = (data / csv_name).read_bytes()
    assert supplement["csv"] == csv_name, supplement["csv"]
    assert hashlib.sha256(contents).hexdigest() == supplement["csv_sha256"], csv_name
    (folder / csv_name).write_bytes(contents)

    result = json.loads(execute(argv))
    assert result["endpoint"] == 2022, result["endpoint"]
    diagnostics = result["diagnostics"]["groups"]
    for records in (supplement["cases"], result["groups"], diagnostics):
        assert sorted(row["group"] for row in records) == sorted(expected), csv_name
    for case in supplement["cases"]:
        assert tuple(case["terms"]) == expected[case["group"]][0], case["group"]
    for group in result["groups"]:
        name = group["group"]
        terms, first_leader, _ = expected[name]
        assert sorted(group["variants"]) == sorted(terms), name
        years = group["years"]
        assert [item["year"] for item in years] == list(range(1900, 2023)), name
        assert years[0]["ranks"][0]["variant"] == first_leader, (name, first_leader)
    for stats in diagnostics:
        name = stats["group"]
        changes = stats["leader_changes"]
        assert changes["changes"] == expected[name][2], (name, changes)
        assert changes["comparable_annual_transitions"] == 122, (name, changes)


def markdown_links(content):
    return re.findall(r"(?<!!)\[[^\]\n]+\]\(([^\s)]+)\)", content)


def check_navigation(page, content, marker, expected):
    expected = sorted(expected)
    matches = [line for line in content.splitlines() if marker in line]
    assert len(matches) == 1, (page.name, marker)
    links = sorted(markdown_links(matches[0]))
    assert links == expected, (page.name, links, expected)
    assert all((page.parent / target).is_file() for target in links), (page.name, links)


def check_localized_page(page, content, lang, argv, supplement_argv):
    links = set(markdown_links(content))
    targets = [f"data/{argv[1]}", "data/sources.json", f"README.{lang}.html"]
    if lang == "zh-CN":
        targets.append(f"data/{supplement_argv[1]}")
        assert f"`{' '.join(supplement_argv)}`" in content, (lang, supplement_argv)
    for target in targets:
        assert target in links and (page.parent / target).is_file(), (lang, target)
    target = f"media/pair-{lang}.svg"
    assert re.search(rf"!\[[^\n\]]+\]\({re.escape(target)}\)", content), (lang, target)
    hero = f"media/lead-{lang}.svg"
    still = f"media/lead-{lang}-still.svg"
    site = "https://computational-social-science.github.io/ngram-dynamics/i18n/"
    live = f"{site}README.{lang}.html"
    # GitHub starts a separate HTML block when <source> begins a new line.
    # Keep the fallback and animated image inside the same clickable picture.
    source = f'<source media="(prefers-reduced-motion: reduce)" srcset="{still}">'
    opening = f'<a href="{live}"><picture>{source}<img src="{hero}"'
    assert live in links and re.search(
        rf'^{re.escape(opening)} alt="[^"\n]+"></picture></a>$', content, re.MULTILINE), lang
    for resource in (target, hero, still):
        assert (page.parent / resource).is_file(), (lang, resource)
    assert f"`{' '.join(argv)}`" in content, (lang, argv)


def guide_blocks(folder, case, execute):
    lang, corpus, _, start, a, b, switches = case
    guides = ROOT / "docs" / "i18n"
    page = guides / f"README.{lang}.md"
    content = page.read_text(encoding="utf8")
    siblings = [f"README.{other}.md" for other, *_ in CASES if other not in (lang, "en")]
    csv_name = f"pair-{lang}.csv"
    csv_path = f"data/{csv_name}"
    argv = ["trd", csv_name, "--endpoint", "2022", "--diagnostics"]
    supplement_argv = ["trd", "english-collections.csv", "--endpoint", "2022", "--diagnostics"]
    if lang == "en":
        check_navigation(page, content, "**English**", siblings)
        check_supplement(guides, folder, supplement_argv, execute)
    else:
        english = "[English](../../README.md)"
        check_navigation(page, content, english, [*siblings, "../../README.md"])
        check_localized_page(page, content, lang, argv, supplement_argv)

    shutil.copyfile(guides / csv_path, folder / csv_name)
    result = json.loads(execute(argv))
    group, = result["groups"]
    assert group["group"] == corpus and result["endpoint"] == 2022, (lang, corpus)
    assert sorted(group["variants"]) == sorted([a, b]), (lang, group["variants"])
    assert [item["year"] for item in group["years"]] == list(range(start, 2023)), (lang, start)
    stats, = result["diagnostics"]["groups"]
    assert stats["group"] == corpus, (lang, stats["group"])
    changes = stats["leader_changes"]
    assert changes["changes"] == switches, (lang, changes)
    assert changes["comparable_annual_transitions"] == 2022 - start, (lang, changes)
    blocks = re.findall(r"```(python|sh)\n(.*?)\n```", content, re.S)
    expected = {"en": 7, "zh-CN": 6}.get(lang, 5)
    assert len(blocks) == expected, (lang, len(blocks), expected)
    return blocks


def installed_entry_points():
    scripts = Path(sysconfig.get_path("scripts")).resolve()
    suffix = ".exe" if os.name == "nt" else ""
    entry_points = {}
    for name in ("trd", "usage-frequency"):
        executable = scripts / f"{name}{suffix}"
        entry_point = shutil.which(str(executable))
        if entry_point is None:
            raise RuntimeError(f"Installed command is unavailable: {executable}")
        entry_points[name] = entry_point
    return scripts, entry_points


def execute_blocks(folder, blocks, execute, installed, published):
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
    return outputs, commands


def check(work, snapshots, published):
    installed = version("ngram-dynamics")
    if published:
        assert installed == published, (installed, published)
    english = ROOT / "README.md"
    peers = (f"docs/i18n/README.{lang}.md" for lang, *_ in CASES if lang != "en")
    check_navigation(english, english.read_text(encoding="utf8"), "**English**", peers)
    cache = work / "cache"
    populate(cache, snapshots)
    scripts, entry_points = installed_entry_points()
    env = dict(os.environ, USAGE_FREQUENCY_CACHE=str(cache), PYTHONUTF8="1", PIP_NO_INDEX="1",
               PATH=str(scripts) + os.pathsep + os.environ["PATH"])
    env.pop("PYTHONPATH", None)

    def execute(argv):
        command = [entry_points.get(argv[0], argv[0]), *argv[1:]]
        run = subprocess.run(command, cwd=folder, env=env, capture_output=True, encoding="utf-8", timeout=45)
        if run.returncode:
            raise RuntimeError(f"{lang} {argv[0]} {run.stderr[:700]}")
        return run.stdout.strip()

    for case in CASES:
        lang, _, _, start, _, _, switches = case
        folder = work / lang
        folder.mkdir()
        blocks = guide_blocks(folder, case, execute)
        outputs, commands = execute_blocks(folder, blocks, execute, installed, published)
        assert outputs[0] == "1 1" and outputs[1] == f"{switches if snapshots else 0} {2022-start}", outputs
        if lang in ("en", "zh-CN"):
            expected = ARCHIVED if snapshots else [
                f"{code} {term} 0 {ratio} {ratio}" for code in ("en-US", "en-GB")
                for term, ratio in (("toward", 0.5), ("color", 0.75))]
            assert outputs[2].splitlines() == expected, outputs[2]
        assert commands == (9 if lang == "en" else 6)
        print(installed, lang, commands, "CLI commands,", len(outputs), "Python examples, archive CSV OK", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", type=Path, help="December 2026 snapshots instead of synthetic data")
    parser.add_argument("--published", help="Require the installed PyPI version and matching guide pins")
    args = parser.parse_args()
    subprocess.run([sys.executable, str(ROOT / "scripts" / "render_guide_pairs.py"), "--check"], check=True)
    with tempfile.TemporaryDirectory() as temp:
        check(Path(temp), args.snapshots, args.published)
