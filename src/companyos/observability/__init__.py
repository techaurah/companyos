"""Observability: cost accounting, structured logs, optional tracing.

All three work with zero extra infrastructure. Tracing is env-driven and
no-ops cleanly when OpenTelemetry is not installed or not enabled, so
LangSmith and Langfuse stay options, never requirements.
"""

from companyos.observability.cost import CostTracker
from companyos.observability.logging import setup_logging
from companyos.observability.tracing import trace_span, tracing_enabled

__all__ = ["CostTracker", "setup_logging", "trace_span", "tracing_enabled"]
