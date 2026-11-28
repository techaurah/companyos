"""Word-based cost accounting.

CompanyOS measures model usage in words in v1 (providers report tokens;
the fake model and offline paths report words, and words are the common
denominator every path can supply). A small rate table prices usage per
1,000 words so the budget guard and the CFO report share one set of
numbers. Rates are configuration, not measurements: override them per
deployment as provider pricing changes.
"""

from __future__ import annotations

# USD per 1,000 words (prompt plus response), by model name.
DEFAULT_RATES_PER_1K_WORDS: dict[str, float] = {
    "fake-company-model": 0.0,
    "fake": 0.0,
    "default": 0.01,
}


class CostTracker:
    """Accumulates usage entries and priced totals across a run."""

    def __init__(self, rates: dict[str, float] | None = None):
        self.rates = {**DEFAULT_RATES_PER_1K_WORDS, **(rates or {})}
        self.entries: list[dict] = []
        self.total_prompt_words = 0
        self.total_response_words = 0
        self.total_cost_usd = 0.0

    def _rate_for(self, model_name: str) -> float:
        return self.rates.get(model_name, self.rates["default"])

    def record(
        self,
        role: str,
        model_name: str,
        prompt_words: int,
        response_words: int,
    ) -> dict:
        """Record one model call and return its priced entry."""
        words = int(prompt_words) + int(response_words)
        cost = round(words / 1000.0 * self._rate_for(model_name), 6)
        entry = {
            "role": role,
            "model": model_name,
            "prompt_words": int(prompt_words),
            "response_words": int(response_words),
            "words": words,
            "cost_usd": cost,
        }
        self.entries.append(entry)
        self.total_prompt_words += int(prompt_words)
        self.total_response_words += int(response_words)
        self.total_cost_usd = round(self.total_cost_usd + cost, 6)
        return entry

    def summary(self) -> dict:
        """Return totals overall, per role, and per model."""
        by_role: dict[str, dict] = {}
        by_model: dict[str, dict] = {}
        for entry in self.entries:
            for bucket, key in ((by_role, entry["role"]), (by_model, entry["model"])):
                slot = bucket.setdefault(key, {"calls": 0, "words": 0, "cost_usd": 0.0})
                slot["calls"] += 1
                slot["words"] += entry["words"]
                slot["cost_usd"] = round(slot["cost_usd"] + entry["cost_usd"], 6)
        return {
            "calls": len(self.entries),
            "prompt_words": self.total_prompt_words,
            "response_words": self.total_response_words,
            "total_words": self.total_prompt_words + self.total_response_words,
            "total_cost_usd": self.total_cost_usd,
            "by_role": by_role,
            "by_model": by_model,
        }
