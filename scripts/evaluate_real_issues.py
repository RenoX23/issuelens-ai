"""Evaluate document retrieval against independently sourced React reports."""

import json
from pathlib import Path

from scripts.react_search import ReactSearch, tokens


def main() -> None:
    """Report page-level hit@3 for manually labeled real issue paraphrases."""
    cases = json.loads(
        Path("data/retrieval-real-cases.json").read_text(encoding="utf-8")
    )
    search = ReactSearch(Path("data/react-corpus.json"))
    results = []
    for case in cases:
        paths = [item["path"] for item in search.search(case["query"])]
        query_terms = set(tokens(case["query"]))
        baseline = sorted(
            search.passages,
            key=lambda passage: -len(query_terms & set(tokens(passage["excerpt"]))),
        )[:3]
        results.append(
            {
                "id": case["id"],
                "source": case["source"],
                "expected_path": "src/content/" + case["expected_path"],
                "retrieved_paths": paths,
                "hit": "src/content/" + case["expected_path"] in paths,
                "baseline_hit": "src/content/" + case["expected_path"]
                in {item["path"] for item in baseline},
            }
        )
    print(
        json.dumps(
            {
                "hit_at_3": sum(row["hit"] for row in results),
                "baseline_hit_at_3": sum(row["baseline_hit"] for row in results),
                "total": len(results),
                "cases": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
