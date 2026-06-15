"""Decision engine package: direct or pairwise AHP weighting with TOPSIS."""

from src.decision_engine.analysis import (
    DIRECT_METHOD,
    PAIRWISE_METHOD,
    PreferenceValidationError,
    AnalysisResult,
    analyze,
    calculate_sensitivity,
    calculate_pairwise_weights,
    normalize_direct_weights,
)
from src.decision_engine.criteria import CRITERIA_ORDER, CRITERIA_DIRECTIONS, CRITERIA

__all__ = [
    "DIRECT_METHOD",
    "PAIRWISE_METHOD",
    "PreferenceValidationError",
    "AnalysisResult",
    "analyze",
    "calculate_sensitivity",
    "calculate_pairwise_weights",
    "normalize_direct_weights",
    "CRITERIA_ORDER",
    "CRITERIA_DIRECTIONS",
    "CRITERIA",
]
