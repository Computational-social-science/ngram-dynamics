"""Analyze synthetic annual fractions without network access."""

import csv
import json
from pathlib import Path

from ngram_dynamics import analyze, diagnose


def main():
    source = Path(__file__).with_name("variants.csv")
    with source.open(encoding="utf-8", newline="") as stream:
        report = analyze(csv.DictReader(stream), endpoint=2004)
    print(json.dumps(diagnose(report), indent=2))


if __name__ == "__main__":
    main()
