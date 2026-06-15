"""Seed the database with smartphone specifications and criteria definitions.

Run directly:  ``python -m src.database.seed``
Or call ``seed_database(session)`` programmatically.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from src.database.models import Criterion, Smartphone
from src.decision_engine.criteria import CRITERIA, criterion_seed_rows

logger = logging.getLogger(__name__)

_SEED_FILE = Path(__file__).resolve().parents[2] / "src" / "data" / "smartphones_seed.json"
CATALOG_VERSION = "2026-06-14-audit"
DEFAULT_SOURCE_LABEL = "Capstone seed dataset"

# Criteria definitions
CRITERIA_DEFINITIONS = criterion_seed_rows()


def _load_seed_data(path: Path | None = None) -> List[Dict[str, Any]]:
    """Load smartphone seed data from JSON file."""
    file_path = path or _SEED_FILE
    if not file_path.exists():
        raise FileNotFoundError(f"Seed file not found: {file_path}")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def seed_criteria(db: Session) -> None:
    """Insert criteria definitions (idempotent)."""
    for crit_def in CRITERIA_DEFINITIONS:
        existing = db.query(Criterion).filter_by(id=crit_def["id"]).first()
        if existing is None:
            db.add(Criterion(**crit_def))
        else:
            for key in ("name", "direction", "unit"):
                setattr(existing, key, crit_def[key])
    db.commit()
    logger.info("Criteria seeded: %d definitions", len(CRITERIA_DEFINITIONS))


def seed_smartphones(db: Session, data: List[Dict[str, Any]] | None = None) -> None:
    """Insert smartphone records and their spec values (idempotent)."""
    phones = data or _load_seed_data()

    for phone_data in phones:
        phone_id = phone_data["id"]
        phone = db.query(Smartphone).filter_by(id=phone_id).first()
        is_new = phone is None
        if phone is None:
            phone = Smartphone(id=phone_id)
            db.add(phone)
        phone.brand = phone_data["brand"]
        phone.model_name = phone_data["model_name"]
        phone.image_url = phone_data.get("image_url", "")
        phone.supported_by_cv = phone_data.get("supported_by_cv", True)
        phone.tech_specs = json.dumps(phone_data.get("tech_specs", {}))
        phone.source_label = phone_data.get("source_label", DEFAULT_SOURCE_LABEL)
        phone.source_url = phone_data.get("source_url")
        phone.data_as_of = phone_data.get("data_as_of")
        phone.catalog_version = phone_data.get("catalog_version", CATALOG_VERSION)
        if is_new:
            phone.retired = bool(phone_data.get("retired", False))
        elif "retired" in phone_data:
            phone.retired = bool(phone_data["retired"])
        for criterion in CRITERIA:
            setattr(phone, criterion.smartphone_field, phone_data[criterion.smartphone_field])

    db.commit()
    logger.info("Smartphones seeded: %d records", len(phones))


def seed_database(db: Session, seed_path: Path | None = None) -> None:
    """Run full seed: criteria + smartphones."""
    seed_criteria(db)
    data = _load_seed_data(seed_path) if seed_path else None
    seed_smartphones(db, data)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from src.database.database import init_db, get_db

    init_db()
    db_gen = get_db()
    db = next(db_gen)
    try:
        seed_database(db)
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass
