"""Create or upgrade the current capstone schema.

Revision ID: 0001_current_schema
Revises:
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_current_schema"
down_revision = None
branch_labels = None
depends_on = None


def _columns(inspector, table: str) -> set[str]:
    return {column["name"] for column in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "smartphones" not in tables:
        op.create_table(
            "smartphones",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("brand", sa.String(), nullable=False),
            sa.Column("model_name", sa.String(), nullable=False),
            sa.Column("image_url", sa.String(), nullable=True),
            sa.Column("supported_by_cv", sa.Boolean(), nullable=True),
            sa.Column("tech_specs", sa.Text(), nullable=True),
            sa.Column("price", sa.Float(), nullable=False),
            sa.Column("battery_mah", sa.Float(), nullable=False),
            sa.Column("camera_score", sa.Float(), nullable=False),
            sa.Column("antutu_score", sa.Float(), nullable=False),
            sa.Column("storage_gb", sa.Float(), nullable=False),
            sa.Column("weight_g", sa.Float(), nullable=False),
            sa.Column("charging_watts", sa.Float(), nullable=False),
            sa.Column("screen_ratio", sa.Float(), nullable=False),
            sa.Column("source_label", sa.String(160), nullable=False),
            sa.Column("source_url", sa.String(500), nullable=True),
            sa.Column("data_as_of", sa.String(40), nullable=True),
            sa.Column("catalog_version", sa.String(80), nullable=False),
        )
    else:
        columns = _columns(inspector, "smartphones")
        additions = [
            ("source_label", sa.Column("source_label", sa.String(160), nullable=True)),
            ("source_url", sa.Column("source_url", sa.String(500), nullable=True)),
            ("data_as_of", sa.Column("data_as_of", sa.String(40), nullable=True)),
            ("catalog_version", sa.Column("catalog_version", sa.String(80), nullable=True)),
        ]
        for name, column in additions:
            if name not in columns:
                op.add_column("smartphones", column)

    if "criteria" not in tables:
        op.create_table(
            "criteria",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("name", sa.String(), nullable=False),
            sa.Column("direction", sa.String(), nullable=False),
            sa.Column("unit", sa.String(), nullable=True),
        )

    if "rankings" not in tables:
        op.create_table(
            "rankings",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("method", sa.String(), nullable=True),
            sa.Column("weights_json", sa.Text(), nullable=False),
            sa.Column("results_json", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("title", sa.String(120), nullable=True),
            sa.Column("top_phone_id", sa.String(), nullable=True),
            sa.Column("preference_summary", sa.String(500), nullable=True),
        )
    else:
        columns = _columns(inspector, "rankings")
        additions = [
            ("title", sa.Column("title", sa.String(120), nullable=True)),
            ("top_phone_id", sa.Column("top_phone_id", sa.String(), nullable=True)),
            (
                "preference_summary",
                sa.Column("preference_summary", sa.String(500), nullable=True),
            ),
        ]
        for name, column in additions:
            if name not in columns:
                op.add_column("rankings", column)

    if "smartphone_specs" in tables:
        op.drop_table("smartphone_specs")


def downgrade() -> None:
    pass
