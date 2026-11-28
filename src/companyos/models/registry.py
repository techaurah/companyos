"""Model registry: the CompanyModel protocol and provider selection.

Every agent in CompanyOS talks to a CompanyModel, never to a vendor SDK
directly. With no configuration the registry returns the deterministic
FakeCompanyModel, so the whole system runs offline. Real providers plug
in through the COMPANYOS_MODEL environment variable and stay optional:
their packages are imported lazily and a missing package raises a clear
error instead of breaking the base install.

Tiers (executive, lead, worker) are labels recorded on the adapter; they
let deployments map expensive models to executive roles and cheap ones
to worker roles without changing agent code.
"""

from __future__ import annotations

import os
from typing import Protocol, runtime_checkable

TIERS = ("executive", "lead", "worker")


@runtime_checkable
class CompanyModel(Protocol):
    """The one method every model adapter provides."""

    tier: str

    def respond(self, role: str, prompt: str) -> str:
        """Answer as the given company role. Deterministic for fakes."""
        ...


class _ChatModelAdapter:
    """Adapts a LangChain chat model to the CompanyModel protocol."""

    def __init__(self, chat_model: object, tier: str) -> None:
        self._chat_model = chat_model
        self.tier = tier
        self.calls: list[tuple[str, str]] = []
        self.tokens_used: int = 0

    def respond(self, role: str, prompt: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        self.calls.append((role, prompt))
        message = self._chat_model.invoke(  # type: ignore[attr-defined]
            [
                SystemMessage(content=f"You are the {role} of a company."),
                HumanMessage(content=prompt),
            ]
        )
        usage = getattr(message, "usage_metadata", None) or {}
        if isinstance(usage, dict):
            self.tokens_used += int(usage.get("total_tokens", 0) or 0)
        content = message.content
        return content if isinstance(content, str) else str(content)


def _provider_model(name: str, tier: str) -> CompanyModel:
    """Build a real provider adapter, lazily. Clear error when the
    optional provider package is not installed."""
    model_name = os.environ.get("COMPANYOS_MODEL_NAME", "")
    try:
        if name == "openai":
            from langchain_openai import ChatOpenAI

            chat = ChatOpenAI(model=model_name or "gpt-4o-mini")
        elif name == "anthropic":
            from langchain_anthropic import ChatAnthropic

            chat = ChatAnthropic(model=model_name or "claude-sonnet-4-5")
        else:
            raise RuntimeError(
                f"Unknown COMPANYOS_MODEL value {name!r}. Use 'fake', "
                "'openai', or 'anthropic', or pass a model to get_model."
            )
    except ImportError as exc:
        raise RuntimeError(
            f"COMPANYOS_MODEL={name} needs the optional provider package "
            f"for {name} (for example langchain-{name}), which is not "
            "installed. Install it, or unset COMPANYOS_MODEL to run on "
            "the built-in fake model."
        ) from exc
    return _ChatModelAdapter(chat, tier)


def get_model(tier: str = "worker", model: CompanyModel | None = None) -> CompanyModel:
    """Return the model for a tier.

    An explicitly passed model always wins. Otherwise COMPANYOS_MODEL
    selects the provider; unset or 'fake' returns FakeCompanyModel.
    """
    if model is not None:
        return model
    name = (os.environ.get("COMPANYOS_MODEL") or "fake").strip().lower()
    if name in ("", "fake"):
        from .fake import FakeCompanyModel

        return FakeCompanyModel(tier=tier)
    return _provider_model(name, tier)
