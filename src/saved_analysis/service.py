"""Persistence operations for durable ranking analyses."""

from typing import Any, Mapping

from sqlalchemy.orm import Session

from src.database.models import RankingResult


def save_analysis(
    db: Session,
    *,
    ranking_id: str,
    result: Mapping[str, Any],
    preference_summary: str,
) -> RankingResult:
    record = RankingResult(
        id=ranking_id,
        method=str(result["method"]),
        top_phone_id=str(result["top_match"]["id"]),
        preference_summary=preference_summary,
    )
    record.set_weights(dict(result["weights_used"]))
    record.set_results(dict(result))
    db.add(record)
    db.commit()
    return record


def get_analysis(db: Session, ranking_id: str) -> RankingResult | None:
    return db.query(RankingResult).filter_by(id=ranking_id).first()


def list_analyses(
    db: Session,
    *,
    offset: int,
    limit: int,
) -> tuple[list[RankingResult], int]:
    query = db.query(RankingResult)
    records = (
        query.order_by(RankingResult.created_at.desc(), RankingResult.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return records, query.count()


def rename_analysis(
    db: Session,
    *,
    ranking_id: str,
    title: str,
) -> RankingResult | None:
    record = get_analysis(db, ranking_id)
    if record is None:
        return None
    record.title = title
    db.commit()
    db.refresh(record)
    return record


def delete_analysis(db: Session, ranking_id: str) -> bool:
    record = get_analysis(db, ranking_id)
    if record is None:
        return False
    db.delete(record)
    db.commit()
    return True
