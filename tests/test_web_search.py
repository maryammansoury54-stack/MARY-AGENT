"""Web search for the check-up's 2026 rules section."""
from types import SimpleNamespace as NS

import pytest

from web_search import SearchFailed, Searcher


def test_results_come_back_as_title_url_and_snippet():
    def search(query, limit):
        return [NS(title="EU short-term rental rules", url="https://eur-lex.europa.eu/x",
                   description="Applies from 20 May 2026. " * 40),
                {"title": "No link", "url": None, "description": "dropped"},
                {"title": "Comune di Roma", "url": "https://comune.roma.it/y", "description": None}]

    results = Searcher(search).search("EU short-term rental registration 2026")

    assert [r["url"] for r in results] == ["https://eur-lex.europa.eu/x", "https://comune.roma.it/y"]
    assert results[0]["title"] == "EU short-term rental rules"
    assert len(results[0]["snippet"]) <= 300
    assert results[1]["snippet"] == ""


def test_a_failed_search_says_so_clearly():
    def search(query, limit):
        raise RuntimeError("rate limited")

    with pytest.raises(SearchFailed, match="rate limited"):
        Searcher(search).search("anything")
