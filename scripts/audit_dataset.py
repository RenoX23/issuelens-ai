"""Audit locally obtained benchmark CSVs without printing issue text."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

EXPECTED_COLUMNS = {"repo", "created_at", "label", "title", "body"}
LABELS = {"bug", "feature", "question"}


def digest(path: Path) -> str:
    """Return the SHA-256 of the exact source bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def issue_key(row: dict[str, str]) -> tuple[str, str, str]:
    """Normalize whitespace and case for conservative exact matching."""
    return tuple(
        re.sub(r"\s+", " ", row[k].strip()).casefold()
        for k in ("repo", "title", "body")
    )


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read and validate the required source fields."""
    csv.field_size_limit(16 * 1024 * 1024)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if set(reader.fieldnames or []) != EXPECTED_COLUMNS:
            raise ValueError(f"Unexpected CSV columns in {path}")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError(f"Malformed CSV row in {path}")
    if any(row["label"] not in LABELS or not row["repo"].strip() for row in rows):
        raise ValueError(f"Unexpected label or empty repository in {path}")
    return rows


def audit(train_path: Path, test_path: Path) -> dict:
    """Summarize labels, source hashes and duplicate counts without raw text."""
    result = {}
    keys = {}
    for split, path in (("train", train_path), ("test", test_path)):
        rows = read_rows(path)
        keys[split] = [issue_key(row) for row in rows]
        result[split] = {
            "sha256": digest(path),
            "rows": len(rows),
            "labels": dict(sorted(Counter(row["label"] for row in rows).items())),
            "repositories": dict(sorted(Counter(row["repo"] for row in rows).items())),
            "duplicate_excess": len(rows) - len(set(keys[split])),
        }
    result["cross_split_unique_exact_matches"] = len(
        set(keys["train"]) & set(keys["test"])
    )
    return result


def main() -> None:
    """Print an audit summary for two CSV paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("test", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.train, args.test), indent=2))


if __name__ == "__main__":
    main()
