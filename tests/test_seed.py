from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.database.models import Base, Smartphone
from src.database.seed import seed_smartphones


def test_seed_synchronization_updates_existing_phone():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    original = {
        "id": "phone",
        "brand": "Brand",
        "model_name": "Original",
        "price": 100,
        "battery_mah": 4000,
        "camera_score": 100,
        "antutu_score": 1000,
        "storage_gb": 128,
        "weight_g": 200,
        "charging_watts": 30,
        "screen_ratio": 0.8,
    }
    updated = {**original, "model_name": "Updated", "price": 120}
    with Session(engine) as session:
        seed_smartphones(session, [original])
        seed_smartphones(session, [updated])
        phone = session.get(Smartphone, "phone")
        assert phone.model_name == "Updated"
        assert phone.price == 120
        assert phone.source_label == "Capstone seed dataset"
        assert phone.data_as_of is None
        assert phone.retired is False


def test_seed_requires_explicit_retirement_and_supports_reactivation():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    phone_data = {
        "id": "phone",
        "brand": "Brand",
        "model_name": "Phone",
        "price": 100,
        "battery_mah": 4000,
        "camera_score": 100,
        "antutu_score": 1000,
        "storage_gb": 128,
        "weight_g": 200,
        "charging_watts": 30,
        "screen_ratio": 0.8,
    }
    with Session(engine) as session:
        seed_smartphones(session, [phone_data])
        seed_smartphones(session, [{**phone_data, "model_name": "Still active"}])
        assert session.get(Smartphone, "phone").retired is False

        seed_smartphones(session, [{**phone_data, "retired": True}])
        assert session.get(Smartphone, "phone").retired is True

        seed_smartphones(session, [{**phone_data, "retired": False}])
        assert session.get(Smartphone, "phone").retired is False
