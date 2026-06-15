"""Catalog queries that consistently apply soft-retirement rules."""

from sqlalchemy.orm import Session

from src.database.models import Smartphone


def list_active_phones(db: Session) -> list[Smartphone]:
    return db.query(Smartphone).filter(Smartphone.retired.is_(False)).all()


def get_active_phone(db: Session, phone_id: str) -> Smartphone | None:
    return (
        db.query(Smartphone)
        .filter(Smartphone.id == phone_id, Smartphone.retired.is_(False))
        .first()
    )
