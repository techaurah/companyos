"""Long-term company memory over the LangGraph Store.

Checkpoints hold execution state; the Store holds knowledge: the company
profile, brand facts, and lessons each department learns. Accessors here
are the only supported way departments read and write that knowledge.
"""

from companyos.memory.store import (
    default_store,
    get_lessons,
    get_profile,
    put_lesson,
    put_profile,
)

__all__ = [
    "default_store",
    "get_lessons",
    "get_profile",
    "put_lesson",
    "put_profile",
]
