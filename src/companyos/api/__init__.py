"""FastAPI surface for CompanyOS.

The self-hosted default deployment path: start missions, inspect thread
state, and work the approval inbox over HTTP. The graph is injected, so
tests and embedders can pass any object with invoke and get_state.
"""

from companyos.api.app import create_app

__all__ = ["create_app"]
