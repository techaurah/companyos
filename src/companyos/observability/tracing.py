"""Optional OpenTelemetry tracing.

Tracing is env-driven (COMPANYOS_TRACING=on) and deliberately soft:
OpenTelemetry is imported lazily, and when it is disabled or not installed
``trace_span`` is a clean no-op. CompanyOS never hard-depends on a tracing
backend; Langfuse, MLflow, Opik, or LangSmith can consume the spans (or
their own callbacks) without code changes here.
"""

from __future__ import annotations

import os
from contextlib import contextmanager

_TRUTHY = {"1", "true", "yes", "on"}


def tracing_enabled(env: dict | None = None) -> bool:
    """Return True when COMPANYOS_TRACING is set to a truthy value."""
    environ = os.environ if env is None else env
    return environ.get("COMPANYOS_TRACING", "").strip().lower() in _TRUTHY


@contextmanager
def trace_span(name: str):
    """Context manager wrapping a unit of work in a span when enabled.

    Yields the span when tracing is live, otherwise None. Never raises
    because tracing is unavailable.
    """
    if not tracing_enabled():
        yield None
        return
    try:
        from opentelemetry import trace
    except Exception:
        yield None
        return
    tracer = trace.get_tracer("companyos")
    with tracer.start_as_current_span(name) as span:
        yield span
