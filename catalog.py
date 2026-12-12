"""Validate the art catalogue and optionally build a reproducible metadata split."""

import argparse
import csv
import hashlib
import os
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path
from tempfile import NamedTemporaryFile
import unicodedata


FIELDS = (
    "AUTHOR", "BORN-DIED", "TITLE", "DATE", "TECHNIQUE", "LOCATION",
    "URL", "FORM", "TYPE", "SCHOOL", "TIMEFRAME",
)


def rows(source):
    """Read the original semicolon-delimited UTF-8 catalogue, including its BOM."""
    reader = csv.DictReader(source, delimiter=";", strict=True)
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


@contextmanager
def new_manifest(path):
    """Write privately, then publish the complete file without replacing any destination."""
    if os.path.lexists(path):
        raise FileExistsError(f"Destination already exists: {path}")
    stream = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=path.parent, prefix=".catalog-", delete=False
    )
    try:
        with stream:
            writer = csv.DictWriter(stream, fieldnames=(*FIELDS, "split"))
            writer.writeheader()
            yield writer
        # A concurrent export can still create path during validation. Hard-link creation
        # fails atomically in that case, unlike replace() or a second exists() check.
        os.link(stream.name, path)
    finally:
        Path(stream.name).unlink(missing_ok=True)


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
        form = args.form.casefold() if args.form else None
        school = args.school.casefold() if args.school else None
        counts = Counter()
        assignments = {}
        destination = new_manifest(args.output) if args.output else nullcontext()
        with args.catalog.open(encoding="utf-8-sig", newline="") as source, destination as writer:
            for row in rows(source):
                if form and row["FORM"].casefold() != form:
                    continue
                if school and row["SCHOOL"].casefold() != school:
                    continue
                author = row["AUTHOR"]
                if author not in assignments:
                    assignments[author] = split_for(author, args.validation_percent)
                split = assignments[author]
                counts[split] += 1
                if writer is not None:
                    writer.writerow(dict(row, split=split))
            if not counts:
                raise ValueError("No records match the selection")
    except (csv.Error, ValueError, OSError) as exc:
        parser.error(str(exc))

    print(f"{sum(counts.values())} works, {len(assignments)} author labels")
    print(f"{counts['train']} train, {counts['validation']} validation")


if __name__ == "__main__":
    main()
