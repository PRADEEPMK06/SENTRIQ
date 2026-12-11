"""Add fingerprint, summary and occurrence tracking to incidents.

Revision 0001 builds tables from the current model metadata, so on a fresh database these
columns may already exist. Each step therefore checks the live schema first.
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_COLUMNS = (
    sa.Column("fingerprint", sa.String(64), nullable=True),
    sa.Column("summary", sa.Text(), nullable=True),
    sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
    sa.Column("quiet_scans", sa.Integer(), nullable=False, server_default="0"),
    sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing = {column["name"] for column in inspector.get_columns("incidents")}
    for column in _COLUMNS:
        if column.name not in existing:
            op.add_column("incidents", column.copy())
    indexes = {index["name"] for index in inspector.get_indexes("incidents")}
    if "ix_incidents_fingerprint" not in indexes:
        op.create_index("ix_incidents_fingerprint", "incidents", ["fingerprint"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    indexes = {index["name"] for index in inspector.get_indexes("incidents")}
    if "ix_incidents_fingerprint" in indexes:
        op.drop_index("ix_incidents_fingerprint", table_name="incidents")
    existing = {column["name"] for column in inspector.get_columns("incidents")}
    for column in reversed(_COLUMNS):
        if column.name in existing:
            op.drop_column("incidents", column.name)
