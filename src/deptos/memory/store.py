"""Store accessors for company profile and department lessons.

Namespaces follow the architecture research:

- profile: ("company", company_id), key "profile"
- lessons: ("company", company_id, "dept", department), one item per lesson

Values are plain dicts. The store is passed in as the first argument so any
LangGraph Store backend works: InMemoryStore locally and in tests,
SqliteStore or PostgresStore in real deployments. ``default_store()``
returns an InMemoryStore for demos and tests.
"""

from __future__ import annotations

from langgraph.store.memory import InMemoryStore

PROFILE_KEY = "profile"


def default_store() -> InMemoryStore:
    """Return a fresh in-memory store (tests and offline demos)."""
    return InMemoryStore()


def _profile_namespace(company_id: str) -> tuple:
    return ("company", company_id)


def _lessons_namespace(company_id: str, department: str) -> tuple:
    return ("company", company_id, "dept", department)


def put_profile(store, company_id: str, profile: dict) -> None:
    """Save the company profile (name, industry, goals, brand facts)."""
    store.put(_profile_namespace(company_id), PROFILE_KEY, dict(profile))


def get_profile(store, company_id: str) -> dict | None:
    """Return the company profile dict, or None if none was saved."""
    item = store.get(_profile_namespace(company_id), PROFILE_KEY)
    return None if item is None else dict(item.value)


def put_lesson(store, company_id: str, department: str, lesson: dict) -> str:
    """Save one lesson for a department and return its key.

    The lesson dict should carry an "id" when the caller has one; otherwise
    a stable key is derived from its text so re-saving the same lesson
    overwrites rather than duplicates.
    """
    value = dict(lesson)
    key = str(value.get("id") or _lesson_key(value))
    value.setdefault("id", key)
    store.put(_lessons_namespace(company_id, department), key, value)
    return key


def get_lessons(store, company_id: str, department: str) -> list[dict]:
    """Return all lessons saved for a department, oldest first by key."""
    items = store.search(_lessons_namespace(company_id, department), limit=1000)
    return [dict(item.value) for item in items]


def _lesson_key(lesson: dict) -> str:
    text = str(lesson.get("text") or lesson.get("lesson") or "lesson")
    slug = "-".join(text.lower().split())[:48].strip("-") or "lesson"
    return f"lesson-{slug}"
