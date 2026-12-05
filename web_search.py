"""Web search (Firecrawl), used before writing the check-up's 2026 rules section."""

SNIPPET_CHARS = 300


class SearchFailed(Exception):
    """The search service did not answer; Mary says so instead of writing from memory."""


def _field(item, name):
    return item.get(name) if isinstance(item, dict) else getattr(item, name, None)


class Searcher:
    def __init__(self, search, limit=5):
        self._search = search  # (query, limit) -> items with title, url, description
        self.limit = limit

    def search(self, query):
        try:
            items = self._search(query, self.limit) or []
        except Exception as e:
            raise SearchFailed(f"web search failed ({e})") from e
        return [{"title": _field(i, "title") or "",
                 "url": _field(i, "url"),
                 "snippet": (_field(i, "description") or "")[:SNIPPET_CHARS]}
                for i in items if _field(i, "url")]


def firecrawl_search(api_key=None):
    """The real search: Firecrawl's web search (works keyless, rate-limited)."""
    from firecrawl import Firecrawl

    client = Firecrawl(api_key=api_key or None)

    def search(query, limit):
        return client.search(query, limit=limit).web

    return search
