"""Model access: the CompanyModel protocol, registry, and fake model."""

from .fake import FakeCompanyModel
from .registry import TIERS, CompanyModel, get_model

__all__ = ["TIERS", "CompanyModel", "FakeCompanyModel", "get_model"]
