#!/usr/bin/env python3
"""Export the verified over+correction public Viewer example for the web demo."""

import argparse
import csv
import json
from decimal import Decimal
from pathlib import Path

from ngram_dynamics import analyze_viewer, verify
from temporal_rank.observed import compare_zeros


ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("overcorrection", "over-correction", "over correction")
CSV_COLUMNS = ("group", "year", "variant", "frequency")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_directory", type=Path, help="Offline-exported Google Books Viewer run")
    args = parser.parse_args()

    totals = verify(args.input_directory)
    report = analyze_viewer(args.input_directory, family="over+correction", endpoint=2022,
                            start_year=1800)
    group = report["groups"][0]
    assert group["group"] == "over+correction"
    rows = []
    csv_rows = []
    for year_row in group["years"]:
        by_variant = year_row["fractions"]
        values = [by_variant[name] for name in VARIANTS]
        decimals = [Decimal(value) if value is not None else None for value in values]
        positive = []
        if year_row["ranks"] is not None:
            positive = [VARIANTS.index(item["variant"]) for item in year_row["ranks"]]
        observed = []
        if all(value is not None for value in decimals) and len(set(decimals)) == 3:
            observed = sorted(range(3), key=decimals.__getitem__, reverse=True)
        rows.append({"year": year_row["year"], "values": values,
                     "positive": positive, "observed": observed})
        for name, value in zip(VARIANTS, values):
            if value is not None:
                csv_rows.append({"group": "over+correction", "year": year_row["year"],
                                 "variant": name, "frequency": value})

    zero_report = compare_zeros(report)["groups"][0]["full_menu"]["counts"]
    positive_totals = zero_report["positive_only"]
    common = [row for row in rows if 1955 <= row["year"] <= 1964]
    common_pos = sum(bool(a["positive"] and b["positive"]) for a, b in zip(common, common[1:]))
    leader_changes = sum(a["positive"][0] != b["positive"][0]
                         for a, b in zip(rows, rows[1:]) if a["positive"] and b["positive"])
    common_changes = sum(a["positive"][0] != b["positive"][0]
                         for a, b in zip(common, common[1:]) if a["positive"] and b["positive"])
    if len(csv_rows) != 669 or [row["year"] for row in rows] != list(range(1800, 2023)):
        raise ValueError("Expected a complete 1800–2022 panel with 669 primary observations")
    if report["viewer_source"]["corpus"] != "en":
        raise ValueError("The acquired Viewer run is not the English corpus")
    if positive_totals["comparable_adjacent_transitions"] != 137 or leader_changes != 17:
        raise ValueError("Full-calendar positive TRD totals do not match the reference")
    if len(common) != 10 or common_pos != 9 or common_changes != 3:
        raise ValueError("1955–1964 common-window totals do not match the reference")

    csv_path = ROOT / "docs" / "observations.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(csv_rows)
    js_path = ROOT / "docs" / "observations.js"
    payload = {"forms": list(VARIANTS), "rows": rows}
    js_path.write_text("window.NGRAM_EXAMPLE = " + json.dumps(payload, separators=(",", ":")) + ";\n",
                       encoding="utf-8")
    print(json.dumps({"verified_counts": totals, "primary_observations": len(csv_rows),
                      "year_rows": len(rows), "calendar_full_menu": zero_report,
                      "positive_leader_changes": leader_changes,
                      "common_window": {"observations": len(common), "comparable_transitions": common_pos,
                                        "leader_changes": common_changes}}, sort_keys=True))


if __name__ == "__main__":
    main()
