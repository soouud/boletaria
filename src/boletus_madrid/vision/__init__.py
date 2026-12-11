"""Boletáculo Vision v1.0 — Iberian Boletus curation, safety losses, and anti-forgetting helpers."""

from .boletaculo_vision import (
    DEFAULT_BASE_REPO,
    IBERIAN_CLASSES,
    RETENTION_ANCHOR_SPECIES,
    build_torch_components,
    compute_dhash,
    evaluate_iberian_metrics,
    group_stratified_split,
    hamming_distance,
)

__all__ = [
    "DEFAULT_BASE_REPO",
    "IBERIAN_CLASSES",
    "RETENTION_ANCHOR_SPECIES",
    "build_torch_components",
    "compute_dhash",
    "evaluate_iberian_metrics",
    "group_stratified_split",
    "hamming_distance",
]
