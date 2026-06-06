"""market intelligence layer

Revision ID: 002_market_intelligence_layer
Revises: 001_initial_schema
Create Date: 2026-04-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_market_intelligence_layer"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    buying_stage_v2 = postgresql.ENUM(
        "problem_aware",
        "solution_aware",
        "vendor_evaluating",
        "in_poc",
        "post_purchase",
        "regret",
        "none",
        name="buying_stage_v2",
    )
    counter_signal_type = postgresql.ENUM(
        "already_purchased_competitor",
        "already_purchased_us",
        "rejected_us",
        "churned_from_competitor",
        "churned_from_us",
        "burned_by_outreach",
        "out_of_icp",
        name="counter_signal_type",
    )
    hijack_opportunity = postgresql.ENUM(
        "competitor_alternatives_ask",
        "competitor_complaint",
        "stack_replacement",
        "feature_gap",
        "none",
        name="hijack_opportunity",
    )
    playbook_trigger_type = postgresql.ENUM(
        "intent_threshold",
        "competitor_hijack",
        "counter_signal",
        "buying_stage",
        "keyword_match",
        "composite",
        name="playbook_trigger_type",
    )
    playbook_run_state = postgresql.ENUM(
        "pending",
        "running",
        "waiting",
        "completed",
        "failed",
        "cancelled",
        name="playbook_run_state",
    )
    memory_type = postgresql.ENUM(
        "preference",
        "objection",
        "interest",
        "context",
        "interaction",
        "competitive",
        "timing",
        name="memory_type",
    )

    bind = op.get_bind()
    for enum_type in [
        buying_stage_v2,
        counter_signal_type,
        hijack_opportunity,
        playbook_trigger_type,
        playbook_run_state,
        memory_type,
    ]:
        enum_type.create(bind, checkfirst=True)

    # The enum types are created above with checkfirst=True. Table definitions
    # must then reference the existing Postgres types, otherwise SQLAlchemy
    # emits a second CREATE TYPE during op.create_table().
    buying_stage_v2 = postgresql.ENUM(name="buying_stage_v2", create_type=False)
    counter_signal_type = postgresql.ENUM(name="counter_signal_type", create_type=False)
    hijack_opportunity = postgresql.ENUM(name="hijack_opportunity", create_type=False)
    playbook_trigger_type = postgresql.ENUM(name="playbook_trigger_type", create_type=False)
    playbook_run_state = postgresql.ENUM(name="playbook_run_state", create_type=False)
    memory_type = postgresql.ENUM(name="memory_type", create_type=False)

    inspector = sa.inspect(bind)
    signal_score_columns = {
        column["name"] for column in inspector.get_columns("signal_scores")
    }
    if "explainability" not in signal_score_columns:
        op.add_column(
            "signal_scores",
            sa.Column("explainability", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        )

    op.create_table(
        "signal_intelligence",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("signal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("buying_stage_v2", buying_stage_v2, server_default="none", nullable=False),
        sa.Column("counter_signal_type", counter_signal_type, nullable=True),
        sa.Column("hijack_opportunity", hijack_opportunity, server_default="none", nullable=False),
        sa.Column("competitor_mentions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ecosystem_mentions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("pre_visit", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("first_visit_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("receipts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("suggested_citation", sa.String(length=1024), nullable=True),
        sa.Column("model_version", sa.String(length=50), nullable=False),
        sa.Column("extracted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signal_id"], ["signals.signal_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("signal_id"),
    )
    op.create_index("ix_signal_intelligence_org_stage", "signal_intelligence", ["org_id", "buying_stage_v2"])
    op.create_index("ix_signal_intelligence_org_pre_visit", "signal_intelligence", ["org_id", "pre_visit"])

    op.create_table(
        "playbooks",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("trigger_type", playbook_trigger_type, nullable=False),
        sa.Column("trigger_config", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("action_sequence", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("max_runs_per_day", sa.Integer(), server_default="50", nullable=False),
        sa.Column("require_human_approval", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("total_runs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("successful_runs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("meetings_booked", sa.Integer(), server_default="0", nullable=False),
        sa.Column("revenue_influenced", sa.Float(), server_default="0", nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "playbook_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("playbook_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("signal_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("state", playbook_run_state, server_default="pending", nullable=False),
        sa.Column("current_step", sa.Integer(), server_default="0", nullable=False),
        sa.Column("execution_log", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("workflow_id", sa.String(length=255), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["playbook_id"], ["playbooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signal_id"], ["signals.signal_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_playbook_runs_org_state", "playbook_runs", ["org_id", "state"])

    op.create_table(
        "reputation_capital",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("platform", postgresql.ENUM(name="platform_type", create_type=False), nullable=False),
        sa.Column("community", sa.String(length=255), nullable=False),
        sa.Column("account_handle", sa.String(length=255), nullable=False),
        sa.Column("karma", sa.Integer(), server_default="0", nullable=False),
        sa.Column("helpful_posts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("outreach_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("outreach_replies", sa.Integer(), server_default="0", nullable=False),
        sa.Column("downvote_ratio", sa.Float(), server_default="0", nullable=False),
        sa.Column("health_score", sa.Float(), server_default="100", nullable=False),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("banned_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_engaged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "platform", "community", "account_handle", name="uq_reputation_org_platform_community_handle"),
    )

    op.create_table(
        "prospect_memory",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prospect_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("memory_type", memory_type, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("context", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("source_signal_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mem0_id", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["prospect_id"], ["prospects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_signal_id"], ["signals.signal_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_prospect_memory_org_prospect", "prospect_memory", ["org_id", "prospect_id"])

    op.create_table(
        "warm_paths",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prospect_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("path_nodes", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("path_edges", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("path_length", sa.Integer(), server_default="0", nullable=False),
        sa.Column("strength_score", sa.Float(), server_default="0", nullable=False),
        sa.Column("last_computed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["prospect_id"], ["prospects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_warm_paths_org_strength", "warm_paths", ["org_id", "strength_score"])


def downgrade() -> None:
    op.drop_index("ix_warm_paths_org_strength", table_name="warm_paths")
    op.drop_table("warm_paths")
    op.drop_index("ix_prospect_memory_org_prospect", table_name="prospect_memory")
    op.drop_table("prospect_memory")
    op.drop_table("reputation_capital")
    op.drop_index("ix_playbook_runs_org_state", table_name="playbook_runs")
    op.drop_table("playbook_runs")
    op.drop_table("playbooks")
    op.drop_index("ix_signal_intelligence_org_pre_visit", table_name="signal_intelligence")
    op.drop_index("ix_signal_intelligence_org_stage", table_name="signal_intelligence")
    op.drop_table("signal_intelligence")
    op.drop_column("signal_scores", "explainability")

    bind = op.get_bind()
    for enum_name in [
        "memory_type",
        "playbook_run_state",
        "playbook_trigger_type",
        "hijack_opportunity",
        "counter_signal_type",
        "buying_stage_v2",
    ]:
        postgresql.ENUM(name=enum_name).drop(bind, checkfirst=True)
