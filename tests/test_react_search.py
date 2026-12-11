"""Check expanded retrieval boundaries using the pinned corpus."""

import unittest
from pathlib import Path

from scripts.react_search import ReactSearch


class ReactSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.search = ReactSearch(Path("data/react-corpus.json"))

    def test_common_react_problem_retrieves_cited_source(self) -> None:
        rows = self.search.search("Why does React useEffect run twice in Strict Mode?")
        self.assertTrue(any("useEffect.md" in row["path"] for row in rows))
        self.assertTrue(all("#L" in row["source"] for row in rows))
        self.assertEqual(len(rows), len({row["path"] for row in rows}))

    def test_empty_and_kubernetes_inputs_do_not_produce_matches(self) -> None:
        self.assertEqual(self.search.search(""), [])
        self.assertEqual(self.search.search("The pods are failing"), [])

    def test_invalid_limit_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.search.search("React state", limit=0)
