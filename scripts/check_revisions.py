"""Reproduce edition comparisons from the two local validation directories."""

import argparse
import csv
from decimal import Decimal
from pathlib import Path

from ngram_dynamics import compare_editions


def contrasts(previous, versions):
    for base in ("en-US", "en-GB", "en", "en-fiction"):
        current = versions / base
        old, middle = (versions / f"{base}-{v}" for v in ("2012", "2019"))
        for left, right, end in [(previous/base, current, 2022), (old, middle, 2008), (middle, current, 2008)]:
            for pair in [("toward", "towards"), ("color", "colour")]:
                r = compare_editions(left, right, terms=pair, split_year=1970, start_year=1900, endpoint=end)
                test = r["holdout"]
                data = [v["relative_change"] for y in r["years"] for v in y["cells"].values()
                        if v["relative_change"] is not None]
                yield dict(before=left.name, after=right.name, pair="/".join(pair), last_year=end,
                           training_p95=r["budget"], positive_cells=len(data),
                           changed_cells=sum(Decimal(x) != 0 for x in data),
                           within_1pct=sum(Decimal(x) <= Decimal(".01") for x in data),
                           holdout_within=test["within_budget"], holdout_n=test["positive_cells"],
                           heldout_abs_log_shift_median=test["median_absolute_log_ratio_shift"],
                           heldout_leader_disagreements=len(test["disagreements"]),
                           all_leader_disagreements=sum(bool(y["before_leader"] and y["after_leader"] and
                                                             y["before_leader"] != y["after_leader"])
                                                        for y in r["years"]),
                           before_manifest=r["manifest_sha256"][0], after_manifest=r["manifest_sha256"][1])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path)
    cli.add_argument("versions", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    rows = list(contrasts(args.previous, args.versions))
    with args.output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
