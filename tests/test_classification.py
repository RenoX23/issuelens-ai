"""Check baseline behavior and reject unverified source files."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.classification_baselines import issue_text, report, rule_label
from scripts.classification_data import prepare


class ClassificationTests(unittest.TestCase):
    def test_rule_predictions_and_metadata_exclusion(self):
        self.assertEqual(rule_label("A crash on startup"), "bug")
        self.assertEqual(rule_label("Feature request"), "feature")
        self.assertEqual(rule_label("How does this work?"), "question")
        row = {
            "title": "How?",
            "body": "Details",
            "label": "bug",
            "repo": "secret/repo",
        }
        self.assertEqual(issue_text(row), "How?\nDetails")

    def test_metrics_include_empty_classes(self):
        result = report([{"label": "bug", "repo": "example"}], ["bug"])
        self.assertEqual(result["overall"]["bug"]["support"], 1)
        self.assertEqual(result["overall"]["feature"]["support"], 0)

    def test_unpinned_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            for filename in ("issues_train.csv", "issues_test.csv"):
                (Path(directory) / filename).write_text("unexpected", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                prepare(Path(directory))

    def test_split_removes_duplicates_and_test_overlap(self):
        rows = [
            {"title": f"title {i}", "body": "text", "repo": "repo", "label": "bug"}
            for i in range(15)
        ]
        train = rows + [rows[0]]
        test = [rows[1]]
        with (
            patch(
                "scripts.classification_data.digest",
                side_effect=[
                    "18dc42a30aa33dccadb723ad3baeb164d38bff521496f985ca2791c26b8939f5",
                    "4f7d8619d4e5adbea126e548fd8c214449288f3a93bb3bc130c54cd307af7e85",
                ],
            ),
            patch("scripts.classification_data.read_rows", side_effect=[train, test]),
        ):
            fit, validation, heldout, metadata = prepare(Path("unused"))
        self.assertEqual(metadata["removed_train_rows"], 2)
        self.assertEqual(len(fit) + len(validation), 14)
        self.assertEqual(heldout, test)
        self.assertTrue(
            {row["title"] for row in fit}.isdisjoint(row["title"] for row in validation)
        )
        self.assertNotIn(rows[1], fit + validation)


if __name__ == "__main__":
    unittest.main()
