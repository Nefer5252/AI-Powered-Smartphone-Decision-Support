import numpy as np
import pytest

from src.decision_engine.analysis import (
    DIRECT_METHOD,
    PreferenceValidationError,
    analyze,
    calculate_pairwise_weights,
    normalize_direct_weights,
)
from src.decision_engine.criteria import CRITERIA_ORDER


def _weights(value=1.0):
    return {criterion: value for criterion in CRITERIA_ORDER}


def _phone(phone_id, value):
    return {
        "id": phone_id,
        "brand": "Test",
        "model_name": phone_id,
        **{criterion: value for criterion in CRITERIA_ORDER},
    }


def test_direct_weights_are_strict_and_normalized():
    weights = normalize_direct_weights(_weights())
    assert set(weights) == set(CRITERIA_ORDER)
    assert sum(weights.values()) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "weights",
    [
        {},
        {**_weights(), "unknown": 1},
        {**_weights(), "price": -1},
        {**_weights(), "price": float("nan")},
        _weights(0),
    ],
)
def test_invalid_direct_weights_are_rejected(weights):
    with pytest.raises(PreferenceValidationError):
        normalize_direct_weights(weights)


def test_direct_analysis_reports_truthful_method_and_deterministic_ties():
    result = analyze([_phone("b", 1), _phone("a", 1)], direct_weights=_weights())
    assert result["method"] == DIRECT_METHOD
    assert [entry["id"] for entry in result["rankings"]] == ["a", "b"]
    assert result["weighting_evidence"]["mode"] == "direct_weighting"


def test_analysis_rejects_an_empty_alternative_set():
    with pytest.raises(PreferenceValidationError, match="At least one alternative"):
        analyze([], direct_weights=_weights())


@pytest.mark.parametrize(
    "matrix",
    [
        np.ones((7, 7)),
        np.zeros((8, 8)),
        np.full((8, 8), np.nan),
        np.full((8, 8), 2.0),
    ],
)
def test_invalid_pairwise_matrices_are_rejected(matrix):
    with pytest.raises(PreferenceValidationError):
        calculate_pairwise_weights(matrix)


def test_consistent_pairwise_matrix_has_zero_consistency_ratio():
    priorities = np.arange(1, len(CRITERIA_ORDER) + 1, dtype=float)
    matrix = priorities[:, None] / priorities[None, :]
    evidence = calculate_pairwise_weights(matrix)
    expected = priorities / priorities.sum()
    actual = np.array([evidence.weights[criterion] for criterion in CRITERIA_ORDER])
    assert actual == pytest.approx(expected, abs=1e-10)
    assert evidence.consistency_ratio == pytest.approx(0.0, abs=1e-10)
    assert evidence.is_consistent
    assert sum(evidence.weights.values()) == pytest.approx(1.0)


def test_sensitivity_is_deterministic_and_reports_each_criterion():
    phones = [
        _phone("a", 10),
        _phone("b", 8),
        _phone("c", 6),
    ]
    result = analyze(phones, direct_weights=_weights())
    sensitivity = result["sensitivity"]
    assert sensitivity["perturbation_fraction"] == pytest.approx(0.10)
    assert len(sensitivity["scenarios"]) == len(CRITERIA_ORDER)
    assert sensitivity["base_winner_id"] == result["top_match"]["id"]
    assert len(sensitivity["most_influential_criteria"]) == 3
