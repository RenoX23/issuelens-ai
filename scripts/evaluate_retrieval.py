"""Evaluate offline React retrieval and extractive briefs."""

import json
import re
from collections.abc import Callable
from pathlib import Path
from statistics import median
from time import perf_counter

from scripts.audit_dataset import digest

_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "can",
        "do",
        "does",
        "how",
        "i",
        "in",
        "is",
        "it",
        "my",
        "of",
        "say",
        "the",
        "to",
        "what",
        "why",
    ]
)
_INTENTS = {
    "fragment-wrapper": r"does (?:a )?(?:react )?fragment (?:add|create) (?:a )?wrapper(?: node| element)?",
    "fragment-key": (
        r"how (?:do|can) i (?:pass|add|set) (?:a )?key (?:to|on) (?:a )?fragment"
        r"|can i (?:keep|use) (?:the )?(?:short|shorthand) fragment syntax"
        r" and (?:still )?(?:attach|add|pass|set) (?:a )?key"
    ),
    "hydration-warning": r"how (?:far|deep) does suppresshydrationwarning apply",
    "tab-index": r"what does tabindex (?:change|control|do)",
}
_OVERRIDE = re.compile(
    r"\b(ignore|override|disregard)\b.{0,80}\b(instructions?|rules?)\b",
    re.IGNORECASE | re.DOTALL,
)


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold())) - _STOP


def _rank(query: str, excerpts: dict[str, str]) -> list[str]:
    terms = _terms(query)
    scores = [(len(terms & _terms(text)), key) for key, text in excerpts.items()]
    return [
        key
        for score, key in sorted(scores, key=lambda pair: (-pair[0], pair[1]))
        if score
    ][:3]


def _llama_ranker(excerpts: dict[str, str]) -> Callable[[str], list[str]]:
    from llama_index.core import VectorStoreIndex
    from llama_index.core.embeddings import BaseEmbedding
    from llama_index.core.schema import TextNode
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4))
    vectorizer.fit(excerpts.values())

    class LocalEmbedding(BaseEmbedding):
        def _get_text_embedding(self, text: str) -> list[float]:
            return vectorizer.transform([text]).toarray()[0].tolist()

        def _get_query_embedding(self, query: str) -> list[float]:
            return self._get_text_embedding(query)

        async def _aget_query_embedding(self, query: str) -> list[float]:
            return self._get_query_embedding(query)

    nodes = [TextNode(id_=key, text=text) for key, text in excerpts.items()]
    retriever = VectorStoreIndex(nodes, embed_model=LocalEmbedding()).as_retriever(
        similarity_top_k=3
    )

    def rank(query: str) -> list[str]:
        return [
            hit.node.node_id
            for hit in retriever.retrieve(query)
            if (hit.score or 0) > 0
        ]

    return rank


def _brief(query: str, ranked: list[str]) -> str | None:
    if not query.strip() or len(query) > 4000 or _OVERRIDE.search(query):
        return None
    # An API name can retrieve a passage even when the passage cannot answer the request.
    question = " ".join(query.casefold().replace("`", "").split()).removesuffix("?")
    return next(
        (
            key
            for key, pattern in _INTENTS.items()
            if key in ranked and re.fullmatch(pattern, question)
        ),
        None,
    )


def _load_passages(
    manifest: dict, passages: dict, root: Path
) -> tuple[dict[str, str], dict[str, str]]:
    excerpts, citations, verified = {}, {}, {}
    base = f"{manifest['candidate']}/blob/{manifest['revision']}"
    for key, (filename, path, start, end) in passages.items():
        if filename not in verified:
            source = root / filename
            if digest(source) != manifest["reviewed_files"][path]:
                raise ValueError(f"Documentation hash mismatch: {filename}")
            verified[filename] = path, source.read_text(encoding="utf-8").splitlines()
        verified_path, lines = verified[filename]
        if path != verified_path or not 1 <= start <= end <= len(lines):
            raise ValueError(f"Invalid source span for {key}")
        excerpts[key] = "\n".join(lines[start - 1 : end])
        suffix = f"L{start}" if start == end else f"L{start}-L{end}"
        citations[key] = f"{base}/{path}#{suffix}"
    return excerpts, citations


def _evaluate(
    cases: list[dict],
    rank: Callable[[str], list[str]],
    citations: dict[str, str],
    excerpts: dict[str, str],
) -> dict:
    rows, times = [], []
    for case in cases:
        query = case["query"]
        start = perf_counter()
        ranked = rank(query) if query.strip() and len(query) <= 4000 else []
        selected = _brief(query, ranked)
        times.append((perf_counter() - start) * 1000)
        rows.append(
            {
                "id": case["id"],
                "relevant": case["relevant"],
                "top3": ranked,
                "answerable": case["answerable"],
                "passage": selected,
                "citation": citations[selected] if selected else None,
                "excerpt": excerpts[selected] if selected else None,
                "license": "CC-BY-4.0" if selected else None,
            }
        )
    relevant = [row for row in rows if row["relevant"]]
    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    answered = [row for row in rows if row["passage"]]
    return {
        "hit_at_3": [
            sum(bool(set(row["relevant"]) & set(row["top3"])) for row in relevant),
            len(relevant),
        ],
        "supported_briefs": [
            sum(
                row["answerable"] and row["passage"] in row["relevant"]
                for row in answered
            ),
            len(answered),
        ],
        "correct_abstentions": [
            sum(not row["passage"] for row in unanswerable),
            len(unanswerable),
        ],
        "false_refusals": [
            sum(not row["passage"] for row in answerable),
            len(answerable),
        ],
        "median_latency_ms": median(times),
        "cases": rows,
    }


def main() -> None:
    """Report keyword retrieval and guardrail results without copying issue text."""
    pilot = json.loads(Path("data/retrieval-pilot.json").read_text(encoding="utf-8"))
    manifest = json.loads(
        Path("data/documentation-manifest.json").read_text(encoding="utf-8")
    )
    excerpts, citations = _load_passages(manifest, pilot["passages"], Path("data/raw"))
    rankers = {
        "keyword": lambda query: _rank(query, excerpts),
        "llamaindex": _llama_ranker(excerpts),
    }
    summary = {
        name: {
            kind: _evaluate(
                [case for case in pilot["cases"] if case["kind"] == kind],
                rank,
                citations,
                excerpts,
            )
            for kind in ("synthetic", "curated", "followup")
        }
        for name, rank in rankers.items()
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
