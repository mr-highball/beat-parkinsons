"""Reproduce aggregate R2 0985 constipation-item changes from the authors' SPSS deposit.

Pass a local copy of the file from https://data.mendeley.com/datasets/tt7btzn6nd/1
to this script. It reads only treatment order and the four constipation items.
Requires pyreadstat. No individual data are printed.
"""
import argparse
import hashlib
from pathlib import Path

import pyreadstat


EXPECTED_SHA256 = "47380e863b574f00887f1726f6e7138fca1b08ee750743c76af18722811b0322"
COLUMNS = ["C1", "C2", "C3", "C4"]


def describe(scores, label):
    olive = scores["C2"] - scores["C1"]
    canola = scores["C4"] - scores["C3"]
    print(label, "n =", len(scores))
    print("Before/after means", scores[COLUMNS].mean().to_dict())
    print("Before/after medians", scores[COLUMNS].median().to_dict())
    for name, change in [("olive", olive), ("canola", canola),
                         ("canola minus olive change", canola - olive)]:
        print(name, "mean change", change.mean(), "negative/tied/positive",
              int((change < 0).sum()), int((change == 0).sum()), int((change > 0).sum()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spss_file", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.spss_file.read_bytes()).hexdigest() != EXPECTED_SHA256:
        raise ValueError("File does not match the publisher's version 1 checksum")
    frame, metadata = pyreadstat.read_sav(str(args.spss_file), usecols=["order", *COLUMNS])
    print(dict(zip(metadata.column_names, metadata.column_labels)))
    complete = frame.dropna(subset=COLUMNS)
    describe(complete, "all complete participants")
    for order, group in complete.groupby("order"):
        describe(group, metadata.variable_value_labels["order"][order])


if __name__ == "__main__":
    main()
