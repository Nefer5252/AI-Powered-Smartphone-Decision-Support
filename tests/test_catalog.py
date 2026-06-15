from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.catalog import get_active_phone, list_active_phones
from src.database.models import Base, Smartphone


def _phone(phone_id: str, *, retired: bool) -> Smartphone:
    return Smartphone(
        id=phone_id,
        brand="Brand",
        model_name=phone_id,
        retired=retired,
        price=100,
        battery_mah=4000,
        camera_score=100,
        antutu_score=1000,
        storage_gb=128,
        weight_g=200,
        charging_watts=30,
        screen_ratio=0.8,
    )


def test_catalog_queries_exclude_retired_phones():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([_phone("active", retired=False), _phone("retired", retired=True)])
        session.commit()

        assert [phone.id for phone in list_active_phones(session)] == ["active"]
        assert get_active_phone(session, "active") is not None
        assert get_active_phone(session, "retired") is None
