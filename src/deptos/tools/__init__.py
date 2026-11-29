"""Tool layer for DeptOS departments.

Everything in this package is safe to run offline in v1: web access is an
offline sample provider, publishing is a dry-run outbox, and code helpers
only prepare names and stubs. Real network tools plug in behind the same
interfaces in later versions.
"""

from deptos.tools.code import make_branch_name, run_tests_stub
from deptos.tools.files import ArtifactStore
from deptos.tools.publishing import DryRunPublisher
from deptos.tools.web import (
    OfflineSearchProvider,
    WebFetch,
    WebSearch,
    get_search_provider,
)

__all__ = [
    "ArtifactStore",
    "DryRunPublisher",
    "OfflineSearchProvider",
    "WebFetch",
    "WebSearch",
    "get_search_provider",
    "make_branch_name",
    "run_tests_stub",
]
