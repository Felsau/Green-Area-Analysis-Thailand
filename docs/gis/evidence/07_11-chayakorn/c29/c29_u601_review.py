"""C29: tidy and summarise the human review of the 10 Bangkok U601 sample parcels.

Usage: python -I c29_u601_review.py <sample.csv> [--fix-dates]

--fix-dates rewrites only the `image_date` column in place. Excel saved the dates in
mixed forms (21/2/26, 1/3/2026); every value is read as day/month/year, a 2-digit year
means 20xx, and the result is written as YYYY-MM-DD. Other columns, the UTF-8 BOM and
the line endings are kept as they are.

Without --fix-dates the file is only read and the counts are printed (count and percent).
"""
import csv
import io
import re
import sys
from collections import Counter

DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})$")
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def to_iso(value: str) -> str:
    value = value.strip()
    if ISO.match(value):
        return value
    m = DATE.match(value)
    if not m:
        raise ValueError(f"unexpected image_date: {value!r}")
    day, month, year = int(m.group(1)), int(m.group(2)), m.group(3)
    year_n = 2000 + int(year) if len(year) == 2 else int(year)
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError(f"bad day/month: {value!r}")
    return f"{year_n:04d}-{month:02d}-{day:02d}"


def main() -> int:
    path = sys.argv[1]
    fix = "--fix-dates" in sys.argv[2:]
    raw = open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    fields = list(rows[0].keys())

    if fix:
        changes = []
        for r in rows:
            new = to_iso(r["image_date"])
            if new != r["image_date"]:
                changes.append((r["k"], r["image_date"], new))
                r["image_date"] = new
        out = io.StringIO(newline="")
        w = csv.DictWriter(out, fieldnames=fields, lineterminator=newline)
        w.writeheader()
        w.writerows(rows)
        data = out.getvalue().encode("utf-8")
        open(path, "wb").write((b"\xef\xbb\xbf" if bom else b"") + data)
        for k, old, new in changes:
            print(f"k={k}: {old} -> {new}")
        print(f"image_date changed: {len(changes)}")

    n = len(rows)
    print(f"parcels: {n}")
    for label, col in (("observed", "observed"), ("public_access", "public_access")):
        for value, count in sorted(Counter(r[col] for r in rows).items(), key=lambda x: (-x[1], x[0])):
            print(f"{label}={value}: {count}/{n} ({100 * count / n:.0f}%)")
    dates = sorted(r["image_date"] for r in rows)
    print(f"image_date range: {dates[0]} .. {dates[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
