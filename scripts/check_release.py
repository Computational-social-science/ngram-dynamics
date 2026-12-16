"""Smoke-test the installed release and the offline README example."""
from importlib.metadata import version
from pathlib import Path
import re
import tarfile
import tomllib
import zipfile

from ngram_dynamics import __version__, analyze

root = Path(__file__).resolve().parents[1]
project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
v = project["version"]
assert v == __version__ == version("ngram-dynamics")
assert project["authors"] == [{"name": "Zhiwen Hu"}]
assert project["license"] == "MIT"
readme = (root / "README.md").read_text(encoding="utf-8")
cff = (root / "CITATION.cff").read_text(encoding="utf-8")
bib = (root / "CITATION.bib").read_text(encoding="utf-8")
assert f'version: "{v}"' in cff and f"version   = {{{v}}}" in bib
assert all(f"/releases/tag/v{v}" in text for text in (readme, cff, bib))
assert "family-names: Hu" in cff and "given-names: Zhiwen" in cff
assert "Hu, Zhiwen" in bib
for path in re.findall(r"/blob/main/([^#)]+)", readme):
    assert (root / path).is_file(), path

wheel, = (root / "dist").glob("*.whl")
source, = (root / "dist").glob("*.tar.gz")
assert wheel.name == f"ngram_dynamics-{v}-py3-none-any.whl"
assert source.name == f"ngram_dynamics-{v}.tar.gz"
with zipfile.ZipFile(wheel) as archive:
    assert archive.testzip() is None
    files = set(archive.namelist())
    for name in ("ngram_dynamics", "temporal_rank", "usage_frequency"):
        assert f"{name}/__init__.py" in files
    assert all(f.endswith(".py") or ".dist-info/" in f for f in files)
with tarfile.open(source) as archive:
    entries = archive.getnames()
    for path in ("LICENSE", "pyproject.toml", "CITATION.cff", "CITATION.bib", "examples/variants.csv"):
        assert f"ngram_dynamics-{v}/{path}" in entries
    assert all("/raw/" not in f and "__pycache__" not in f for f in entries)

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
print(f"Verified installed ngram-dynamics {v}, both archives, citation and offline controls.")
