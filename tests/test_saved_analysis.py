from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.database.models import Base, RankingResult
from src.saved_analysis.service import list_analyses


def _ranking(ranking_id: str, created_at: datetime) -> RankingResult:
    return RankingResult(
        id=ranking_id,
        method="Direct Weighting + TOPSIS",
        weights_json="{}",
        results_json="{}",
        created_at=created_at,
    )


def test_saved_analyses_are_newest_first_and_paginated():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    now = datetime(2026, 6, 14, 12, 0, 0)
    with Session(engine) as session:
        session.add_all([
            _ranking("oldest", now - timedelta(days=2)),
            _ranking("newest", now),
            _ranking("middle", now - timedelta(days=1)),
        ])
        session.commit()

        records, total = list_analyses(session, offset=1, limit=1)

    assert total == 3
    assert [record.id for record in records] == ["middle"]
