"""Compare the expanded React search against word-overlap retrieval."""

import json
from pathlib import Path

from scripts.react_search import ReactSearch, tokens


def main() -> None:
    """Report document-level hit@3 for synthetic regression questions."""
    cases = json.loads(
        Path("data/retrieval-regression.json").read_text(encoding="utf-8")
    )
    search = ReactSearch(Path("data/react-corpus.json"))
    outcomes = []
    for case in cases:
        query_terms = set(tokens(case["query"]))
        overlap = sorted(
            search.passages,
            key=lambda passage: -len(query_terms & set(tokens(passage["excerpt"]))),
        )
        baseline_paths = {item["path"] for item in overlap[:3]}
        ranked_paths = {item["path"] for item in search.search(case["query"])}
        target = "src/content/" + case["expected_path"]
        outcomes.append(
            {
                "expected_path": target,
                "baseline_hit": target in baseline_paths,
                "bm25_hit": target in ranked_paths,
            }
        )
    print(
        json.dumps(
            {
                "cases": len(outcomes),
                "baseline_hit_at_3": sum(item["baseline_hit"] for item in outcomes),
                "bm25_hit_at_3": sum(item["bm25_hit"] for item in outcomes),
                "outcomes": outcomes,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
