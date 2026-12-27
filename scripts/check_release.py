"""Smoke-test the installed release and the offline README example."""
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path
import re
import tarfile
import tomllib
import zipfile

from ngram_dynamics import __version__, analyze

root = Path(__file__).resolve().parents[1]
project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
v = project["version"]
installed = distribution("ngram-dynamics")
assert v == __version__ == installed.version
assert project["authors"] == [{"name": "Zhiwen Hu"}]
assert project["license"] == "MIT"
readme = (root / "README.md").read_text(encoding="utf-8")
cff = (root / "CITATION.cff").read_text(encoding="utf-8")
bib = (root / "CITATION.bib").read_text(encoding="utf-8")
# During development the citation and public installation examples still
# identify the released distribution. A release must match its own version.
published = "0.2.1" if v == "0.3.0.dev6" else v
assert f'version: "{published}"' in cff and f"version   = {{{published}}}" in bib
assert all(f"/releases/tag/v{published}" in text for text in (readme, cff, bib))
assert "family-names: Hu" in cff and "given-names: Zhiwen" in cff
assert "Hu, Zhiwen" in bib
for manual in ("usage-frequency.md", "temporal-rank.md"):
    pins = re.findall(r"ngram-dynamics(?:\[trend\])?==([0-9.]+)", (root / "docs" / manual).read_text(encoding="utf-8"))
    assert pins and set(pins) == {published}, (manual, pins)
assert f"/releases/tag/v{published}" in (root / "docs/index.html").read_text(encoding="utf-8")
for path in re.findall(r"/blob/main/([^#)]+)", readme):
    assert (root / path).is_file(), path

wheel, = (root / "dist").glob("*.whl")
source, = (root / "dist").glob("*.tar.gz")
assert wheel.name == f"ngram_dynamics-{v}-py3-none-any.whl"
assert source.name == f"ngram_dynamics-{v}.tar.gz"
modules = {path.relative_to(root / "src").as_posix(): path.read_bytes()
           for path in (root / "src").rglob("*.py")}
with zipfile.ZipFile(wheel) as archive:
    assert archive.testzip() is None
    files = set(archive.namelist())
    for name in ("ngram_dynamics", "temporal_rank", "usage_frequency"):
        init = f"{name}/__init__.py"
        assert init in files
        assert Path(import_module(name).__file__).resolve() == installed.locate_file(init).resolve(), name
    assert all(f.endswith(".py") or ".dist-info/" in f for f in files)
    assert {f for f in files if f.endswith(".py")} == set(modules)
    for name, expected in modules.items():
        assert archive.read(name) == expected, f"Wheel differs from source: {name}"
        assert installed.locate_file(name).read_bytes() == expected, f"Installation differs from source: {name}"
with tarfile.open(source) as archive:
    entries = archive.getnames()
    for path in ("LICENSE", "pyproject.toml", "CITATION.cff", "CITATION.bib", "examples/variants.csv"):
        assert f"ngram_dynamics-{v}/{path}" in entries
    assert all("/raw/" not in f and "__pycache__" not in f for f in entries)
    for path in (root / "docs/i18n/data").glob("*"):
        member = f"ngram_dynamics-{v}/{path.relative_to(root).as_posix()}"
        assert archive.extractfile(member).read() == path.read_bytes(), f"Missing or changed input: {member}"
    prefix = f"ngram_dynamics-{v}/src/"
    assert {f[len(prefix):] for f in entries if f.startswith(prefix) and f.endswith(".py")} == set(modules)
    for name, expected in modules.items():
        assert archive.extractfile(prefix + name).read() == expected, f"Source archive mismatch: {name}"

rows = [
    {"group": "example", "year": year, "variant": name, "frequency": value}
    for year, a, b in [(2000, "3e-6", "1e-6"), (2001, "2e-6", "4e-6")]
    for name, value in [("A", a), ("B", b)]
]
years = analyze(rows, endpoint=2001)["groups"][0]["years"]
assert [(x["year"], x["ranks"][0]["variant"]) for x in years] == [(2000, "A"), (2001, "B")]
try:
    analyze(rows + rows[:1], endpoint=2001)
except ValueError as exc:
    assert "Duplicate" in str(exc)
else:
    raise AssertionError("Duplicate annual observations passed validation")
print(f"Verified ngram-dynamics {v} across {len(modules)} installed and archived modules, citations and offline controls.")
