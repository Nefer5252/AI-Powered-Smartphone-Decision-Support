from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, inspect, text

from src.database.database import run_migrations


def test_existing_schema_upgrades_without_deleting_database():
    database = Path("data") / f"legacy-test-{uuid4()}.db"
    engine = create_engine(f"sqlite:///{database}")
    try:
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE smartphones ("
                "id VARCHAR PRIMARY KEY, brand VARCHAR NOT NULL, model_name VARCHAR NOT NULL, "
                "price FLOAT NOT NULL, battery_mah FLOAT NOT NULL, camera_score FLOAT NOT NULL, "
                "antutu_score FLOAT NOT NULL, storage_gb FLOAT NOT NULL, weight_g FLOAT NOT NULL, "
                "charging_watts FLOAT NOT NULL, screen_ratio FLOAT NOT NULL)"
            ))
            connection.execute(text(
                "CREATE TABLE criteria (id VARCHAR PRIMARY KEY, name VARCHAR NOT NULL, "
                "direction VARCHAR NOT NULL, unit VARCHAR)"
            ))
            connection.execute(text(
                "CREATE TABLE rankings (id VARCHAR PRIMARY KEY, method VARCHAR, "
                "weights_json TEXT NOT NULL, results_json TEXT NOT NULL, created_at DATETIME)"
            ))
            connection.execute(text(
                "CREATE TABLE smartphone_specs (phone_id VARCHAR, criterion_id VARCHAR, value FLOAT)"
            ))

        run_migrations(f"sqlite:///{database}")
        inspector = inspect(engine)
        assert "smartphone_specs" not in inspector.get_table_names()
        assert {"source_label", "catalog_version", "retired"} <= {
            column["name"] for column in inspector.get_columns("smartphones")
        }
        assert {"title", "top_phone_id", "preference_summary"} <= {
            column["name"] for column in inspector.get_columns("rankings")
        }
    finally:
        engine.dispose()
        database.unlink(missing_ok=True)
