"""Run deterministic CPU classification baselines on the validation split."""

import argparse
import json
import re
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline

from scripts.classification_data import prepare

LABELS = ["bug", "feature", "question"]


def issue_text(row: dict[str, str]) -> str:
    """Build bounded input without repository or label metadata."""
    return (row["title"] + "\n" + row["body"])[:4000]


def rule_label(text: str) -> str:
    """Apply a fixed keyword baseline with question as the default."""
    text = text.casefold()
    if re.search(r"\b(bug|error|exception|crash|fail(?:ed|ure|ing)?)\b", text):
        return "bug"
    if re.search(r"\b(feature|enhancement|request|proposal)\b", text):
        return "feature"
    return "question"


def report(rows: list[dict[str, str]], predictions: list[str]) -> dict:
    """Calculate overall and per-repository class metrics."""

    def metrics(indices: list[int]) -> dict:
        return classification_report(
            [rows[i]["label"] for i in indices],
            [predictions[i] for i in indices],
            labels=LABELS,
            output_dict=True,
            zero_division=0,
        )

    return {
        "overall": metrics(list(range(len(rows)))),
        "repositories": {
            repo: metrics([i for i, row in enumerate(rows) if row["repo"] == repo])
            for repo in sorted({row["repo"] for row in rows})
        },
    }


def main() -> None:
    """Evaluate fixed baselines on validation or the previously exposed test."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    train, validation, test, metadata = prepare(Path("data/raw"))
    if args.test:
        train, validation = train + validation, test
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=30000),
        LogisticRegression(max_iter=500, random_state=42),
    )
    model.fit([issue_text(row) for row in train], [row["label"] for row in train])
    texts = [issue_text(row) for row in validation]
    output = {
        "split": {
            **metadata,
            "train": len(train),
            "evaluation": len(validation),
            "evaluation_set": "previously_exposed_test" if args.test else "validation",
            "seed": 42,
        },
        "rules": report(validation, [rule_label(text) for text in texts]),
        "tfidf_logistic": report(validation, model.predict(texts).tolist()),
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
