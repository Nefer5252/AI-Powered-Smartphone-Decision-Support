"""Public decision-analysis interface."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence, TypedDict

import numpy as np

from src.decision_engine.criteria import CRITERIA_ORDER
from src.decision_engine.topsis import rank_smartphones

# Saaty's Random Index table (for n = 1 … 10).
_RI: dict[int, float] = {
    1: 0.0,
    2: 0.0,
    3: 0.58,
    4: 0.90,
    5: 1.12,
    6: 1.24,
    7: 1.32,
    8: 1.41,
    9: 1.45,
    10: 1.49,
}


DIRECT_METHOD = "Direct Weighting + TOPSIS"
PAIRWISE_METHOD = "Pairwise AHP + TOPSIS"
SENSITIVITY_PERTURBATION = 0.10


class PreferenceValidationError(ValueError):
    pass


@dataclass(frozen=True)
class PairwiseEvidence:
    weights: dict[str, float]
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    is_consistent: bool


class AnalysisResult(TypedDict):
    method: str
    top_match: dict[str, Any]
    rankings: list[dict[str, Any]]
    weights_used: dict[str, float]
    ideal_best: dict[str, float]
    ideal_worst: dict[str, float]
    criteria_directions: dict[str, str]
    weighting_evidence: dict[str, Any]
    sensitivity: dict[str, Any]


def normalize_direct_weights(values: Mapping[str, Any]) -> dict[str, float]:
    unknown = set(values) - set(CRITERIA_ORDER)
    missing = set(CRITERIA_ORDER) - set(values)
    if unknown:
        raise PreferenceValidationError(f"Unknown criteria: {', '.join(sorted(unknown))}.")
    if missing:
        raise PreferenceValidationError(f"Missing criteria: {', '.join(sorted(missing))}.")

    parsed: list[float] = []
    for criterion in CRITERIA_ORDER:
        value = values[criterion]
        if isinstance(value, bool):
            raise PreferenceValidationError(f"Weight '{criterion}' must be numeric.")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise PreferenceValidationError(f"Weight '{criterion}' must be numeric.") from exc
        if not math.isfinite(number) or number < 0:
            raise PreferenceValidationError(
                f"Weight '{criterion}' must be finite and non-negative."
            )
        parsed.append(number)

    total = sum(parsed)
    if total <= 0:
        raise PreferenceValidationError("At least one criterion weight must be positive.")
    return dict(zip(CRITERIA_ORDER, (value / total for value in parsed)))


def calculate_pairwise_weights(matrix: Sequence[Sequence[float]]) -> PairwiseEvidence:
    values = np.asarray(matrix, dtype=np.float64)
    size = len(CRITERIA_ORDER)
    if values.shape != (size, size):
        raise PreferenceValidationError(f"Pairwise matrix must have shape {size}x{size}.")
    if not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise PreferenceValidationError("Pairwise values must be finite and positive.")
    if not np.allclose(np.diag(values), 1.0, atol=1e-8):
        raise PreferenceValidationError("Pairwise matrix diagonal must contain ones.")
    if not np.allclose(values * values.T, 1.0, rtol=1e-5, atol=1e-5):
        raise PreferenceValidationError("Pairwise matrix must be reciprocal.")

    # Single eigendecomposition for both weights and consistency
    eigenvalues, eigenvectors = np.linalg.eig(values)
    real_eigenvalues = np.real(eigenvalues)

    # Principal eigenvector → weights
    max_idx = int(np.argmax(real_eigenvalues))
    principal = np.real(eigenvectors[:, max_idx])
    principal = np.abs(principal)
    weights_array = principal / principal.sum()

    lambda_max = float(np.max(real_eigenvalues))
    consistency_index = (lambda_max - size) / (size - 1)
    ri = _RI.get(size, 1.49)
    ratio = float(consistency_index / ri) if ri > 0 else 0.0
    return PairwiseEvidence(
        weights=dict(zip(CRITERIA_ORDER, weights_array.tolist())),
        lambda_max=lambda_max,
        consistency_index=consistency_index,
        consistency_ratio=ratio,
        is_consistent=ratio <= 0.10,
    )


def analyze(
    alternatives: list[dict[str, Any]],
    *,
    direct_weights: Mapping[str, Any] | None = None,
    pairwise_matrix: Sequence[Sequence[float]] | None = None,
) -> AnalysisResult:
    if bool(direct_weights is not None) == bool(pairwise_matrix is not None):
        raise PreferenceValidationError(
            "Provide exactly one preference model: direct weights or pairwise matrix."
        )
    if not alternatives:
        raise PreferenceValidationError("At least one alternative is required.")

    if pairwise_matrix is not None:
        pairwise = calculate_pairwise_weights(pairwise_matrix)
        weights = pairwise.weights
        method = PAIRWISE_METHOD
        evidence = {
            "mode": "pairwise_ahp",
            "lambda_max": pairwise.lambda_max,
            "consistency_index": pairwise.consistency_index,
            "consistency_ratio": pairwise.consistency_ratio,
            "is_consistent": pairwise.is_consistent,
        }
    else:
        weights = normalize_direct_weights(direct_weights or {})
        method = DIRECT_METHOD
        evidence = {"mode": "direct_weighting"}

    result = rank_smartphones(alternatives, weights, method=method)
    result["weighting_evidence"] = evidence
    result["sensitivity"] = calculate_sensitivity(
        alternatives,
        weights,
        result,
        perturbation=SENSITIVITY_PERTURBATION,
    )
    return result  # type: ignore[return-value]


def calculate_sensitivity(
    alternatives: list[dict[str, Any]],
    weights: Mapping[str, float],
    base_result: Mapping[str, Any],
    *,
    perturbation: float = SENSITIVITY_PERTURBATION,
) -> dict[str, Any]:
    """Run one-at-a-time positive weight perturbations and summarize rank stability."""
    if not 0 < perturbation < 1:
        raise PreferenceValidationError("Sensitivity perturbation must be between 0 and 1.")

    base_rankings = list(base_result["rankings"])
    base_winner = base_rankings[0]["id"]
    base_positions = {entry["id"]: entry["rank"] for entry in base_rankings}
    base_margin = (
        base_rankings[0]["score"] - base_rankings[1]["score"]
        if len(base_rankings) > 1
        else base_rankings[0]["score"]
    )

    scenarios: list[dict[str, Any]] = []
    for criterion in CRITERIA_ORDER:
        perturbed = dict(weights)
        perturbed[criterion] *= 1 + perturbation
        total = sum(perturbed.values())
        normalized = {key: value / total for key, value in perturbed.items()}
        scenario = rank_smartphones(alternatives, normalized, method=base_result["method"])
        scenario_rankings = scenario["rankings"]
        scenario_positions = {entry["id"]: entry["rank"] for entry in scenario_rankings}
        movements = {
            phone_id: base_positions[phone_id] - scenario_positions[phone_id]
            for phone_id in base_positions
        }
        winner = scenario_rankings[0]["id"]
        score_margin = (
            scenario_rankings[0]["score"] - scenario_rankings[1]["score"]
            if len(scenario_rankings) > 1
            else scenario_rankings[0]["score"]
        )
        scenarios.append(
            {
                "criterion": criterion,
                "winner_id": winner,
                "winner_changed": winner != base_winner,
                "max_rank_movement": max((abs(value) for value in movements.values()), default=0),
                "base_winner_rank": scenario_positions[base_winner],
                "score_margin": round(float(score_margin), 4),
            }
        )

    influential = sorted(
        scenarios,
        key=lambda item: (
            not item["winner_changed"],
            -item["max_rank_movement"],
            item["score_margin"],
            item["criterion"],
        ),
    )
    return {
        "perturbation_fraction": perturbation,
        "base_winner_id": base_winner,
        "base_score_margin": round(float(base_margin), 4),
        "winner_stable": not any(item["winner_changed"] for item in scenarios),
        "most_influential_criteria": [item["criterion"] for item in influential[:3]],
        "scenarios": scenarios,
    }
