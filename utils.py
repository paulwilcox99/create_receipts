import csv
import re
from pathlib import Path


def sanitize_name(name: str) -> str:
    """Lowercase, replace spaces/special chars with underscores, strip extras."""
    name = name.lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    name = name.strip("_")
    return name


def make_filepath(
    receipts_dir: Path,
    vendor: str,
    date: str,
    ext: str,
    used_names: set,
) -> Path:
    """Build a unique filepath, appending _2, _3, etc. on collision."""
    base = f"{sanitize_name(vendor)}_{date}"
    candidate = receipts_dir / f"{base}.{ext}"
    if str(candidate) not in used_names:
        used_names.add(str(candidate))
        return candidate

    counter = 2
    while True:
        candidate = receipts_dir / f"{base}_{counter}.{ext}"
        if str(candidate) not in used_names:
            used_names.add(str(candidate))
            return candidate
        counter += 1


def write_summary_csv(receipts_dir: Path, rows: list[dict]) -> None:
    """Append rows to summary.csv, writing header if file is new."""
    csv_path = receipts_dir / "summary.csv"
    fieldnames = ["date", "description", "amount", "receipt_file", "receipt_type"]
    write_header = not csv_path.exists()

    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def load_summary_csv(receipts_dir: Path) -> set:
    """Return set of (description, date, amount) tuples already processed."""
    csv_path = receipts_dir / "summary.csv"
    if not csv_path.exists():
        return set()

    processed = set()
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                key = (row["description"], row["date"], float(row["amount"]))
                processed.add(key)
            except (KeyError, ValueError):
                pass
    return processed


def load_existing_files(receipts_dir: Path) -> set:
    """Return set of existing receipt file paths as strings."""
    if not receipts_dir.exists():
        return set()
    return {str(p) for p in receipts_dir.iterdir() if p.suffix != ".csv"}
