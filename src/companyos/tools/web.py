"""Web search and fetch interfaces.

v1 ships an offline provider only. It returns canned, clearly labelled
sample sources so departments, tests, and the demo can run with no network
and no API keys. A live provider (Tavily, Brave, SerpAPI, or similar) plugs
in by implementing the same ``search`` method and being returned from
``get_search_provider`` once a provider key is configured.
"""

from __future__ import annotations

import os

OFFLINE_NOTE = (
    "Offline sample data from CompanyOS. Live search needs a provider: set "
    "COMPANYOS_SEARCH_PROVIDER and the matching provider API key."
)


class OfflineSearchProvider:
    """Deterministic canned search results. Never touches the network."""

    name = "offline"
    is_offline = True

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        samples = [
            {
                "title": f"Sample source 1 for '{query}' (offline placeholder)",
                "url": "https://example.invalid/companyos/sample-1",
                "snippet": (
                    "Placeholder snippet. A live provider would return a real "
                    "summary of this source here."
                ),
            },
            {
                "title": f"Sample source 2 for '{query}' (offline placeholder)",
                "url": "https://example.invalid/companyos/sample-2",
                "snippet": (
                    "Placeholder snippet. Treat offline results as shape-only "
                    "test data, never as evidence."
                ),
            },
            {
                "title": f"Sample source 3 for '{query}' (offline placeholder)",
                "url": "https://example.invalid/companyos/sample-3",
                "snippet": (
                    "Placeholder snippet. Configure a live search provider to "
                    "replace this sample with a real result."
                ),
            },
        ]
        results = []
        for sample in samples[: max(0, max_results)]:
            results.append({**sample, "provider": self.name, "note": OFFLINE_NOTE})
        return results


def get_search_provider(env: dict | None = None) -> OfflineSearchProvider:
    """Return the configured search provider.

    Reads COMPANYOS_SEARCH_PROVIDER (default "offline"). v1 only ships the
    offline provider, so any other value falls back to it; the fallback is
    visible on every result through the provider name and note fields.
    """
    environ = os.environ if env is None else env
    requested = environ.get("COMPANYOS_SEARCH_PROVIDER", "offline").strip().lower()
    if requested != "offline":
        # Live providers are not wired in v1. Falling back loudly (the note
        # travels with every result) beats failing silently.
        pass
    return OfflineSearchProvider()


class WebSearch:
    """Search interface used by departments (Research above all)."""

    def __init__(self, provider=None):
        self.provider = provider if provider is not None else get_search_provider()

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        return self.provider.search(query, max_results=max_results)


class WebFetch:
    """Fetch interface. The default path never touches the network."""

    def __init__(self, provider=None):
        self.provider = provider if provider is not None else get_search_provider()

    def fetch(self, url: str) -> dict:
        return {
            "url": url,
            "status": "offline",
            "content": "",
            "provider": getattr(self.provider, "name", "offline"),
            "note": OFFLINE_NOTE,
        }
