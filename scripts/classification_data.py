"""Prepare duplicate-aware classification splits from pinned source files."""

from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold

from scripts.audit_dataset import digest, issue_key, read_rows

TRAIN_SHA = "18dc42a30aa33dccadb723ad3baeb164d38bff521496f985ca2791c26b8939f5"
TEST_SHA = "4f7d8619d4e5adbea126e548fd8c214449288f3a93bb3bc130c54cd307af7e85"


def prepare(
    data_dir: Path,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], dict]:
    """Validate inputs and split training data while isolating exact duplicates."""
    paths = [data_dir / "issues_train.csv", data_dir / "issues_test.csv"]
    for path, expected in zip(paths, (TRAIN_SHA, TEST_SHA)):
        if digest(path) != expected:
            raise ValueError(f"Source hash mismatch: {path}")
    train, test = (read_rows(path) for path in paths)
    test_keys = {issue_key(row) for row in test}
    seen = set()
    clean = []
    for row in train:
        key = issue_key(row)
        if key not in test_keys and key not in seen:
            clean.append(row)
            seen.add(key)
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    strata = [row["repo"] + ":" + row["label"] for row in clean]
    groups = ["\0".join(issue_key(row)) for row in clean]
    train_ids, val_ids = next(splitter.split(clean, strata, groups))
    return (
        [clean[i] for i in train_ids],
        [clean[i] for i in val_ids],
        test,
        {
            "train_source_rows": len(train),
            "removed_train_rows": len(train) - len(clean),
        },
    )
