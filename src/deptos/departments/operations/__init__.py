"""Operations department (Manager): goal decomposition and standup digests."""

from .dept import decompose, execute, plan, report, run, standup_digest
from .graph import build_operations_graph

__all__ = [
    "run",
    "plan",
    "execute",
    "report",
    "decompose",
    "standup_digest",
    "build_operations_graph",
]
