"""Tool layer for CompanyOS departments.

Everything in this package is safe to run offline in v1: web access is an
offline sample provider, publishing is a dry-run outbox, and code helpers
only prepare names and stubs. Real network tools plug in behind the same
interfaces in later versions.
"""

from companyos.tools.code import make_branch_name, run_tests_stub
from companyos.tools.files import ArtifactStore
from companyos.tools.publishing import DryRunPublisher
from companyos.tools.web import (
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
