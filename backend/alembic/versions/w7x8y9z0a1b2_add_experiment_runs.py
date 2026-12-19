"""Add experiment_runs table for Stage 4 Experiment Ledger."""

from alembic import op
import sqlalchemy as sa

revision = "w7x8y9z0a1b2"
down_revision = "v6w7x8y9z0a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "experiment_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "ticket_id",
            sa.String(length=36),
            sa.ForeignKey("research_tickets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "round_number",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column(
            "track",
            sa.String(length=24),
            nullable=False,
            server_default="computational",
        ),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default="completed",
        ),
        sa.Column(
            "hypothesis_object_id",
            sa.String(length=36),
            sa.ForeignKey("research_objects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "protocol_object_id",
            sa.String(length=36),
            sa.ForeignKey("research_objects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "baseline_object_id",
            sa.String(length=36),
            sa.ForeignKey("research_objects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "parent_run_id",
            sa.String(length=36),
            sa.ForeignKey("experiment_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("config_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("metrics_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("anomalies_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("artifacts_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("provenance_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("failure_log", sa.Text(), nullable=True),
        sa.Column(
            "created_by",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_experiment_runs_project_id", "experiment_runs", ["project_id"])
    op.create_index("ix_experiment_runs_ticket_id", "experiment_runs", ["ticket_id"])
    op.create_index("ix_experiment_runs_track", "experiment_runs", ["track"])
    op.create_index("ix_experiment_runs_status", "experiment_runs", ["status"])
    op.create_index(
        "ix_experiment_runs_hypothesis_object_id",
        "experiment_runs",
        ["hypothesis_object_id"],
    )
    op.create_index(
        "ix_experiment_runs_protocol_object_id",
        "experiment_runs",
        ["protocol_object_id"],
    )
    op.create_index(
        "ix_experiment_runs_baseline_object_id",
        "experiment_runs",
        ["baseline_object_id"],
    )
    op.create_index(
        "ix_experiment_runs_parent_run_id", "experiment_runs", ["parent_run_id"]
    )
    op.create_index("ix_experiment_runs_created_by", "experiment_runs", ["created_by"])


def downgrade() -> None:
    op.drop_index("ix_experiment_runs_created_by", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_parent_run_id", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_baseline_object_id", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_protocol_object_id", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_hypothesis_object_id", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_status", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_track", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_ticket_id", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_project_id", table_name="experiment_runs")
    op.drop_table("experiment_runs")
