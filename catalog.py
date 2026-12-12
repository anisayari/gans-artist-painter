"""Validate the art catalogue and optionally build a reproducible metadata split."""

import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path
import unicodedata


FIELDS = (
    "AUTHOR", "BORN-DIED", "TITLE", "DATE", "TECHNIQUE", "LOCATION",
    "URL", "FORM", "TYPE", "SCHOOL", "TIMEFRAME",
)


def rows(source):
    """Read the original semicolon-delimited UTF-8 catalogue, including its BOM."""
    reader = csv.DictReader(source, delimiter=";")
    if reader.fieldnames != list(FIELDS):
        raise ValueError("Unexpected columns. Use the original semicolon-delimited export.")
    known = set()
    for row in reader:
        if None in row or not all((value or "").strip() for value in row.values()):
            raise ValueError(f"Missing or extra fields at line {reader.line_num}")
        url = row["URL"].strip()
        if url in known:
            raise ValueError(f"Repeated URL at line {reader.line_num}")
        known.add(url)
        yield row


def split_for(author, validation_percent=10):
    """Keep the same author label in one split even when the file is reordered."""
    label = unicodedata.normalize("NFC", " ".join(author.casefold().split()))
    bucket = int.from_bytes(hashlib.sha256(label.encode("utf-8")).digest()[:8], "big") % 100
    return "validation" if bucket < validation_percent else "train"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path(__file__).with_name("catalog.csv"))
    parser.add_argument("--form", help="Exact form, e.g. painting")
    parser.add_argument("--school", help="Exact school, e.g. Italian")
    parser.add_argument("--validation-percent", type=int, default=10)
    parser.add_argument("--output", type=Path, help="New CSV path for the selected metadata")
    args = parser.parse_args()
    if not 0 <= args.validation_percent <= 100:
        parser.error("--validation-percent must be between 0 and 100")
    try:
        # Validate all rows before creating any file, even when a filter is used.
        with args.catalog.open(encoding="utf-8-sig", newline="") as source:
            selected = [
                dict(row, split=split_for(row["AUTHOR"], args.validation_percent))
                for row in rows(source)
                if (not args.form or row["FORM"].casefold() == args.form.casefold())
                and (not args.school or row["SCHOOL"].casefold() == args.school.casefold())
            ]
        if not selected:
            parser.error("No records match the selection")
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="") as target:
                writer = csv.DictWriter(target, fieldnames=(*FIELDS, "split"))
                writer.writeheader()
                writer.writerows(selected)
    except (csv.Error, ValueError, OSError) as exc:
        parser.error(str(exc))

    counts = Counter(row["split"] for row in selected)
    print(f"{len(selected)} works, {len({row['AUTHOR'] for row in selected})} author labels")
    print(f"{counts['train']} train, {counts['validation']} validation")


if __name__ == "__main__":
    main()
