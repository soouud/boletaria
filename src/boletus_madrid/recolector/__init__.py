"""Recolector+ assistant package: engine context builder, quota manager, daily brief, chat & vision."""

from .context_builder import build_zone_context
from .service import (
    PLAN_QUOTAS,
    QUICK_PRESETS,
    RECOLECTOR_SYSTEM_PROMPT,
    SAFETY_DISCLAIMER_ES,
    VisionUnavailable,
    QuotaExceededError,
    RecolectorService,
    normalize_plan_key,
)

__all__ = [
    "PLAN_QUOTAS",
    "QUICK_PRESETS",
    "RECOLECTOR_SYSTEM_PROMPT",
    "SAFETY_DISCLAIMER_ES",
    "VisionUnavailable",
    "QuotaExceededError",
    "RecolectorService",
    "build_zone_context",
    "normalize_plan_key",
]
