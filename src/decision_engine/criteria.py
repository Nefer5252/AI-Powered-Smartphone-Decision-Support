"""Canonical smartphone criterion catalog."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CriterionDefinition:
    id: str
    name: str
    unit: str
    direction: str
    smartphone_field: str


CRITERIA = (
    CriterionDefinition("price", "Price", "TRY", "min", "price"),
    CriterionDefinition("battery", "Battery", "mAh", "max", "battery_mah"),
    CriterionDefinition("camera_score", "Camera Score", "points", "max", "camera_score"),
    CriterionDefinition("antutu", "AnTuTu Score", "points", "max", "antutu_score"),
    CriterionDefinition("storage", "Storage", "GB", "max", "storage_gb"),
    CriterionDefinition("weight", "Weight", "g", "min", "weight_g"),
    CriterionDefinition("charging", "Charging Speed", "W", "max", "charging_watts"),
    CriterionDefinition("screen_ratio", "Screen-to-Body Ratio", "ratio", "max", "screen_ratio"),
)

CRITERIA_ORDER = tuple(criterion.id for criterion in CRITERIA)
CRITERIA_BY_ID = {criterion.id: criterion for criterion in CRITERIA}
CRITERIA_DIRECTIONS = {criterion.id: criterion.direction for criterion in CRITERIA}


def criterion_seed_rows() -> list[dict[str, str]]:
    return [
        {key: value for key, value in asdict(criterion).items() if key != "smartphone_field"}
        for criterion in CRITERIA
    ]

