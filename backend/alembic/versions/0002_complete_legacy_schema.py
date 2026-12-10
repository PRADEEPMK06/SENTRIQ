"""Complete tables created by the original partial migration."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


_COLUMNS = {
    "users": {
        "must_change_password": sa.Column(
            "must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    },
    "anomalies": {
        "incident_id": sa.Column("incident_id", sa.Integer(), nullable=True),
        "score": sa.Column("score", sa.Float(), nullable=True),
        "features": sa.Column("features", sa.JSON(), nullable=True),
        "source": sa.Column("source", sa.String(32), nullable=True, server_default="model"),
        "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    },
    "evidence_items": {
        "incident_id": sa.Column("incident_id", sa.Integer(), nullable=True),
        "evidence_id": sa.Column("evidence_id", sa.String(32), nullable=True),
        "source": sa.Column("source", sa.String(32), nullable=True),
        "timestamp": sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        "summary": sa.Column("summary", sa.Text(), nullable=True),
        "raw_excerpt": sa.Column("raw_excerpt", sa.Text(), nullable=True),
        "content_hash": sa.Column("content_hash", sa.String(64), nullable=True),
        "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    },
    "hypotheses": {
        "incident_id": sa.Column("incident_id", sa.Integer(), nullable=True),
        "cause": sa.Column("cause", sa.Text(), nullable=True),
        "confidence": sa.Column("confidence", sa.Float(), nullable=True),
        "evidence_ids": sa.Column("evidence_ids", sa.JSON(), nullable=True),
        "reasoning": sa.Column("reasoning", sa.Text(), nullable=True),
        "suggested_action": sa.Column("suggested_action", sa.Text(), nullable=True),
        "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    },
    "remediations": {
        "incident_id": sa.Column("incident_id", sa.Integer(), nullable=True),
        "action_name": sa.Column("action_name", sa.String(64), nullable=True),
        "parameters": sa.Column("parameters", sa.JSON(), nullable=True),
        "status": sa.Column("status", sa.String(32), nullable=True, server_default="pending_approval"),
        "risk_level": sa.Column("risk_level", sa.String(32), nullable=True, server_default="medium"),
        "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    },
    "approvals": {
        "remediation_id": sa.Column("remediation_id", sa.Integer(), nullable=True),
        "approver_id": sa.Column("approver_id", sa.Integer(), nullable=True),
        "approved": sa.Column("approved", sa.Boolean(), nullable=True),
        "comment": sa.Column("comment", sa.Text(), nullable=True, server_default=""),
        "expires_at": sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    },
    "verifications": {
        "incident_id": sa.Column("incident_id", sa.Integer(), nullable=True),
        "verdict": sa.Column("verdict", sa.String(32), nullable=True),
        "anomaly_score": sa.Column("anomaly_score", sa.Float(), nullable=True),
        "readiness": sa.Column("readiness", sa.Float(), nullable=True),
        "error_rate": sa.Column("error_rate", sa.Float(), nullable=True),
        "details": sa.Column("details", sa.JSON(), nullable=True),
        "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
    },
}


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table_name, columns in _COLUMNS.items():
        existing = {column["name"] for column in inspector.get_columns(table_name)}
        for column_name, column in columns.items():
            if column_name not in existing:
                op.add_column(table_name, column)

    foreign_keys = {
        "anomalies": [("incident_id", "incidents")],
        "evidence_items": [("incident_id", "incidents")],
        "hypotheses": [("incident_id", "incidents")],
        "remediations": [("incident_id", "incidents")],
        "approvals": [("remediation_id", "remediations"), ("approver_id", "users")],
        "verifications": [("incident_id", "incidents")],
    }
    inspector = sa.inspect(op.get_bind())
    for table_name, references in foreign_keys.items():
        existing = inspector.get_foreign_keys(table_name)
        for column_name, target_table in references:
            if not any(
                foreign_key.get("constrained_columns") == [column_name]
                and foreign_key.get("referred_table") == target_table
                for foreign_key in existing
            ):
                op.create_foreign_key(
                    f"fk_{table_name}_{column_name}_{target_table}",
                    table_name,
                    target_table,
                    [column_name],
                    ["id"],
                )

    uniques = sa.inspect(op.get_bind()).get_unique_constraints("evidence_items")
    if not any(
        set(constraint.get("column_names") or []) == {"incident_id", "evidence_id"}
        for constraint in uniques
    ):
        op.create_index(
            "uq_evidence_items_incident_evidence",
            "evidence_items",
            ["incident_id", "evidence_id"],
            unique=True,
        )


def downgrade() -> None:
    op.drop_column("users", "must_change_password")
