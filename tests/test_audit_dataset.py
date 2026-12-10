"""Exercise dataset auditing without using real issue content."""

import csv
import tempfile
import unittest
from pathlib import Path

from scripts.audit_dataset import audit, read_rows


class DatasetAuditTests(unittest.TestCase):
    def test_duplicate_and_cross_split_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            train, test = (Path(directory) / name for name in ("train.csv", "test.csv"))
            fields = ["repo", "created_at", "label", "title", "body"]
            row = dict(
                zip(fields, ["owner/repo", "2020", "bug", " A title ", "body\ntext"])
            )
            for path, rows in (
                (train, [row, row]),
                (test, [{**row, "title": "a TITLE"}]),
            ):
                with path.open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(rows)
            result = audit(train, test)
            self.assertEqual(result["train"]["duplicate_excess"], 1)
            self.assertEqual(result["cross_split_unique_exact_matches"], 1)
            self.assertNotIn("body", str(result))

    def test_rejects_unknown_schema_and_label(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text("repo,label\na,b\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_rows(path)
            path.write_text(
                "repo,created_at,label,title,body\na,2020,other,x,y\n", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                read_rows(path)


if __name__ == "__main__":
    unittest.main()
