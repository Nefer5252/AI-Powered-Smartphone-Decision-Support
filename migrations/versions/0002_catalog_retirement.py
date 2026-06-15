"""Add explicit catalog retirement.

Revision ID: 0002_catalog_retirement
Revises: 0001_current_schema
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_catalog_retirement"
down_revision = "0001_current_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("smartphones")}
    if "retired" not in columns:
        op.add_column(
            "smartphones",
            sa.Column(
                "retired",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("smartphones")}
    if "retired" in columns:
        with op.batch_alter_table("smartphones") as batch_op:
            batch_op.drop_column("retired")
