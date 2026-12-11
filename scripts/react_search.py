"""CPU-only search over the pinned React documentation corpus."""

import json
import math
import re
from collections import Counter
from pathlib import Path

STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "my",
        "of",
        "on",
        "or",
        "our",
        "should",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "this",
        "to",
        "use",
        "using",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "coming",
        "getting",
        "get",
        "failing",
        "error",
        "errors",
        "issue",
        "problem",
    ]
)
TOKEN = re.compile(r"[a-z][a-z0-9_]+", re.IGNORECASE)


def tokens(text: str) -> list[str]:
    """Tokenize identifiers and natural language without modifying source text."""
    return [token for token in TOKEN.findall(text.casefold()) if token not in STOP]


class ReactSearch:
    """Rank source passages using BM25 with documented source-line citations."""

    def __init__(self, path: Path) -> None:
        corpus = json.loads(path.read_text(encoding="utf-8"))
        self.passages = corpus["passages"]
        if not self.passages:
            raise ValueError("React documentation corpus is empty")
        self.counts = [
            Counter(tokens(p["excerpt"] + " " + p["path"].replace("/", " ")))
            for p in self.passages
        ]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average = sum(self.lengths) / len(self.lengths)
        self.document_frequency = Counter(
            token for count in self.counts for token in count
        )

    def search(self, query: str, limit: int = 3) -> list[dict]:
        """Return ranked excerpts, preserving their source attribution."""
        terms = set(tokens(query))
        if limit < 1:
            raise ValueError("Search limit must be positive")
        if not terms or (
            terms & {"kubernetes", "kubectl", "pods", "pod", "docker", "terraform"}
            and not terms & {"react", "reactjs", "jsx", "usestate", "useeffect"}
        ):
            return []
        total = len(self.passages)
        scored = []
        for index, count in enumerate(self.counts):
            score = 0.0
            for term in terms & count.keys():
                frequency = self.document_frequency[term]
                inverse = math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))
                tf = count[term]
                score += (
                    inverse
                    * tf
                    * 2.2
                    / (tf + 1.2 * (0.25 + 0.75 * self.lengths[index] / self.average))
                )
            page_terms = set(tokens(self.passages[index]["path"].rsplit("/", 1)[-1]))
            score += 4 * sum(
                math.log(
                    1
                    + (total - self.document_frequency[term] + 0.5)
                    / (self.document_frequency[term] + 0.5)
                )
                for term in terms & page_terms
                if term in self.document_frequency
            )
            if score:
                scored.append((score, index))
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        results = []
        seen_paths = set()
        for score, index in scored:
            passage = self.passages[index]
            if passage["path"] in seen_paths:
                continue
            seen_paths.add(passage["path"])
            results.append({**passage, "score": round(score, 3)})
            if len(results) == limit:
                break
        return results
