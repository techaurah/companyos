"""FastAPI application factory.

``create_app`` accepts an injected graph so tests and embedders never
depend on the real company graph. With no graph it builds the real one
lazily, backed by an InMemorySaver: right for the API demo and local
evaluation, where approvals resume inside the same process. Production
deployments pass a graph built with a durable checkpointer (Sqlite or
Postgres) so approvals survive restarts.
"""

from __future__ import annotations

from fastapi import FastAPI

from companyos.api import routes_approvals, routes_runs, routes_threads


def create_app(graph=None, checkpointer=None) -> FastAPI:
    """Build the CompanyOS API around a compiled company graph."""
    if graph is None:
        from langgraph.checkpoint.memory import InMemorySaver

        from companyos.graph.company_graph import build_company_graph

        graph = build_company_graph(checkpointer=checkpointer or InMemorySaver())
    app = FastAPI(title="CompanyOS", version="0.1.0")
    app.state.graph = graph
    app.state.checkpointer = checkpointer
    app.include_router(routes_runs.router)
    app.include_router(routes_approvals.router)
    app.include_router(routes_threads.router)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "companyos"}

    return app
