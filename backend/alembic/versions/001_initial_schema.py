"""Initial schema - all tables

Revision ID: 001_initial
Revises: -
Create Date: 2026-03-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID, ENUM

# revision identifiers, used by Alembic.
revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None

# Define enums using postgresql.ENUM with create_type=False
# (types are created via raw SQL to avoid async checkfirst issues)
plan_type = ENUM("starter", "growth", "pro", name="plan_type", create_type=False)
user_role = ENUM("owner", "admin", "manager", "sdr", "viewer", name="user_role", create_type=False)
platform_type = ENUM("reddit", "linkedin", name="platform_type", create_type=False)
engagement_context_type = ENUM("post", "comment", name="engagement_context_type", create_type=False)
signal_status = ENUM("new", "scored", "queued", "executed", "ignored", name="signal_status", create_type=False)
action_type = ENUM("comment", "dm", "ignore", name="action_type", create_type=False)
engagement_state = ENUM(
    "detected", "scored", "queued", "approved", "rejected",
    "sent", "awaiting_reply", "escalated", "done",
    name="engagement_state", create_type=False,
)
crm_platform_type = ENUM("salesforce", "hubspot", name="crm_platform_type", create_type=False)
closed_status_type = ENUM("open", "won", "lost", name="closed_status_type", create_type=False)


def upgrade() -> None:
    # --- Extensions ---
    # pgvector is optional: use a SQL DO block so a missing extension doesn't abort the transaction
    op.execute("""
        DO $$
        BEGIN
            CREATE EXTENSION IF NOT EXISTS vector;
        EXCEPTION WHEN OTHERS THEN
            RAISE NOTICE 'pgvector not available, skipping: %', SQLERRM;
        END $$
    """)
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    # --- Enum types (use raw SQL to avoid SQLAlchemy async checkfirst issues) ---
    op.execute("DO $$ BEGIN CREATE TYPE plan_type AS ENUM ('starter', 'growth', 'pro'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE user_role AS ENUM ('owner', 'admin', 'manager', 'sdr', 'viewer'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE platform_type AS ENUM ('reddit', 'linkedin'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE engagement_context_type AS ENUM ('post', 'comment'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE signal_status AS ENUM ('new', 'scored', 'queued', 'executed', 'ignored'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE action_type AS ENUM ('comment', 'dm', 'ignore'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE engagement_state AS ENUM ('detected', 'scored', 'queued', 'approved', 'rejected', 'sent', 'awaiting_reply', 'escalated', 'done'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE crm_platform_type AS ENUM ('salesforce', 'hubspot'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")
    op.execute("DO $$ BEGIN CREATE TYPE closed_status_type AS ENUM ('open', 'won', 'lost'); EXCEPTION WHEN duplicate_object THEN NULL; END $$")

    # --- Table: organizations ---
    op.create_table(
        "organizations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), unique=True, nullable=False),
        sa.Column("plan", plan_type, nullable=False, server_default="starter"),
        sa.Column("plan_id", sa.String(100), nullable=True),
        sa.Column("signal_count_month", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("icp_config", JSONB, nullable=True),
        sa.Column("scoring_config", JSONB, nullable=True),
        sa.Column("crm_config", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # --- Table: users ---
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=True),
        sa.Column("google_sub", sa.String(255), unique=True, nullable=True),
        sa.Column("role", user_role, nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("tos_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tos_accepted_ip", sa.String(45), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_org_id", "users", ["org_id"])
    op.create_index("ix_users_email", "users", ["email"])

    # --- Table: signals ---
    op.create_table(
        "signals",
        sa.Column("signal_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform", platform_type, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        # content_embedding (vector(1536)) added via raw SQL below
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("author_handle", sa.String(255), nullable=False),
        sa.Column("author_role", sa.String(255), nullable=True),
        sa.Column("company", sa.String(255), nullable=True),
        sa.Column("engagement_context", engagement_context_type, nullable=False),
        sa.Column("platform_metadata", JSONB, nullable=False, server_default="{}"),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingestion_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dedup_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("status", signal_status, nullable=False, server_default="new"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # content_embedding vector column skipped in local dev (pgvector not installed)
    # if _pgvector_available:
    #     op.execute("ALTER TABLE signals ADD COLUMN content_embedding vector(1536)")

    op.create_index("ix_signals_org_id", "signals", ["org_id"])
    op.create_index("ix_signals_status", "signals", ["status"])
    op.create_index("ix_signals_platform", "signals", ["platform"])
    op.create_index("ix_signals_dedup_hash", "signals", ["dedup_hash"])
    op.create_index("ix_signals_org_status", "signals", ["org_id", "status"])
    op.create_index("ix_signals_org_platform", "signals", ["org_id", "platform"])

    # --- Table: signal_scores ---
    op.create_table(
        "signal_scores",
        sa.Column("score_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("signal_id", UUID(as_uuid=True), sa.ForeignKey("signals.signal_id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("icp_match_score", sa.Float(), nullable=False),
        sa.Column("authority_score", sa.Float(), nullable=False),
        sa.Column("intent_probability", sa.Float(), nullable=False),
        sa.Column("urgency_weight", sa.Float(), nullable=False),
        sa.Column("revenue_potential", sa.Float(), nullable=False),
        sa.Column("composite_score", sa.Float(), nullable=False),
        sa.Column("feature_snapshot", JSONB, nullable=False),
        sa.Column("llm_extraction", JSONB, nullable=False),
        sa.Column("model_version", sa.String(50), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_signal_scores_org_id", "signal_scores", ["org_id"])
    op.create_index("ix_signal_scores_signal_id", "signal_scores", ["signal_id"])
    op.create_index("ix_signal_scores_composite", "signal_scores", ["composite_score"])

    # --- Table: prospects ---
    op.create_table(
        "prospects",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_handle", sa.String(255), nullable=False),
        sa.Column("platform", platform_type, nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("company", sa.String(255), nullable=True),
        sa.Column("role_title", sa.String(255), nullable=True),
        sa.Column("linkedin_url", sa.String(512), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("enrichment_data", JSONB, nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("org_id", "author_handle", "platform", name="uq_prospect_org_author_platform"),
    )
    op.create_index("ix_prospects_org_id", "prospects", ["org_id"])
    op.create_index("ix_prospects_email", "prospects", ["email"])
    op.create_index("ix_prospects_author_handle", "prospects", ["author_handle"])

    # --- Table: engagements ---
    op.create_table(
        "engagements",
        sa.Column("engagement_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("signal_id", UUID(as_uuid=True), sa.ForeignKey("signals.signal_id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assigned_to", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action_type", action_type, nullable=False),
        sa.Column("state", engagement_state, nullable=False, server_default="detected"),
        sa.Column("content_generated", sa.Text(), nullable=True),
        sa.Column("content_final", sa.Text(), nullable=True),
        sa.Column("approved_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_status", sa.String(50), nullable=True),
        sa.Column("reply_received", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("reply_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("escalation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_engagements_org_id", "engagements", ["org_id"])
    op.create_index("ix_engagements_signal_id", "engagements", ["signal_id"])
    op.create_index("ix_engagements_state", "engagements", ["state"])
    op.create_index("ix_engagements_org_state", "engagements", ["org_id", "state"])

    # --- Table: revenue_outcomes ---
    op.create_table(
        "revenue_outcomes",
        sa.Column("outcome_id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("signal_id", UUID(as_uuid=True), sa.ForeignKey("signals.signal_id", ondelete="CASCADE"), nullable=False),
        sa.Column("engagement_id", UUID(as_uuid=True), sa.ForeignKey("engagements.engagement_id", ondelete="SET NULL"), nullable=True),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("crm_opportunity_id", sa.String(255), nullable=True),
        sa.Column("crm_contact_id", sa.String(255), nullable=True),
        sa.Column("crm_platform", crm_platform_type, nullable=True),
        sa.Column("meeting_scheduled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("meeting_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opportunity_created", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("opportunity_value", sa.Numeric(12, 2), nullable=True),
        sa.Column("closed_status", closed_status_type, nullable=True),
        sa.Column("close_date", sa.Date(), nullable=True),
        sa.Column("revenue_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_revenue_outcomes_org_id", "revenue_outcomes", ["org_id"])
    op.create_index("ix_revenue_outcomes_signal_id", "revenue_outcomes", ["signal_id"])
    op.create_index("ix_revenue_outcomes_closed_status", "revenue_outcomes", ["closed_status"])


def downgrade() -> None:
    # Drop tables in reverse dependency order
    op.drop_table("revenue_outcomes")
    op.drop_table("engagements")
    op.drop_table("prospects")
    op.drop_table("signal_scores")
    op.drop_table("signals")
    op.drop_table("users")
    op.drop_table("organizations")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS closed_status_type")
    op.execute("DROP TYPE IF EXISTS crm_platform_type")
    op.execute("DROP TYPE IF EXISTS engagement_state")
    op.execute("DROP TYPE IF EXISTS action_type")
    op.execute("DROP TYPE IF EXISTS signal_status")
    op.execute("DROP TYPE IF EXISTS engagement_context_type")
    op.execute("DROP TYPE IF EXISTS platform_type")
    op.execute("DROP TYPE IF EXISTS user_role")
    op.execute("DROP TYPE IF EXISTS plan_type")

    # Drop extensions
    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')
