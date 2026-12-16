"""Cross-check the public plots against the installed package and the CSV download."""
import csv
import json
from decimal import Decimal
from pathlib import Path

from ngram_dynamics import analyze


root = Path(__file__).resolve().parents[1]
script = (root / "docs/observations.js").read_text(encoding="utf-8").strip()
prefix = "window.NGRAM_EXAMPLE = "
assert script.startswith(prefix) and script.endswith(";")
data = json.loads(script[len(prefix):-1])
with (root / "docs/observations.csv").open(encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))
assert len(rows) == 669
raw = {(int(row["year"]), row["variant"]): Decimal(row["frequency"]) for row in rows}
with (root / "examples/overcorrection.csv").open(encoding="utf-8", newline="") as source:
    focus = list(csv.DictReader(source))
assert len(focus) == 30
for row in focus:
    assert raw[int(row["year"]), row["variant"]] == Decimal(row["frequency"])

group, = analyze(rows, endpoint=2022)["groups"]
assert [row["year"] for row in data["rows"]] == list(range(1800, 2023))
for annual, display in zip(group["years"], data["rows"], strict=True):
    fractions = [raw[annual["year"], name] for name in data["forms"]]
    assert annual["year"] == display["year"]
    assert fractions == list(map(Decimal, display["values"]))
    assert display["positive"] == [data["forms"].index(r["variant"]) for r in annual["ranks"] or []]
    order = sorted(range(3), key=fractions.__getitem__, reverse=True) if len(set(fractions)) == 3 else []
    assert display["observed"] == order
for mode, expected in (("positive", (146, 137, 17)), ("observed", (172, 157, 18))):
    orders = [entry[mode] for entry in data["rows"]]
    transitions = [(a, b) for a, b in zip(orders, orders[1:]) if a and b]
    assert (sum(map(bool, orders)), len(transitions), sum(a[0] != b[0] for a, b in transitions)) == expected
print("Verified all 223 years of both rank policies against 669 annual observations.")
