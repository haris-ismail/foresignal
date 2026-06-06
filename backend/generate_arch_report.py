"""Generate Foresignal Complete Codebase Architecture Report PDF."""

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import Flowable
import datetime

OUTPUT = r"C:\Users\Lenovo\Desktop\Current_Projects\Foresignal\Foresignal_Architecture_Report.pdf"

# ── Colour palette ──────────────────────────────────────────────────────────
C_NAVY   = colors.HexColor("#0F172A")
C_BLUE   = colors.HexColor("#3B82F6")
C_CYAN   = colors.HexColor("#06B6D4")
C_GREEN  = colors.HexColor("#10B981")
C_AMBER  = colors.HexColor("#F59E0B")
C_RED    = colors.HexColor("#EF4444")
C_PURPLE = colors.HexColor("#8B5CF6")
C_SLATE  = colors.HexColor("#1E293B")
C_MID    = colors.HexColor("#334155")
C_LIGHT  = colors.HexColor("#64748B")
C_PALE   = colors.HexColor("#F1F5F9")
C_WHITE  = colors.white
C_BLACK  = colors.HexColor("#0F172A")

W, H = A4

def build_styles():
    base = getSampleStyleSheet()
    def s(name, **kw):
        return ParagraphStyle(name, **kw)

    return {
        "cover_title": s("cover_title", fontSize=32, textColor=C_WHITE,
                          fontName="Helvetica-Bold", alignment=TA_CENTER, leading=40),
        "cover_sub":   s("cover_sub",   fontSize=15, textColor=C_CYAN,
                          fontName="Helvetica-Bold", alignment=TA_CENTER, leading=22),
        "cover_meta":  s("cover_meta",  fontSize=10, textColor=C_LIGHT,
                          fontName="Helvetica", alignment=TA_CENTER),
        "h1":  s("h1",  fontSize=20, textColor=C_NAVY, fontName="Helvetica-Bold",
                   spaceBefore=14, spaceAfter=6, leading=26),
        "h2":  s("h2",  fontSize=14, textColor=C_BLUE, fontName="Helvetica-Bold",
                   spaceBefore=10, spaceAfter=4, leading=18),
        "h3":  s("h3",  fontSize=11, textColor=C_SLATE, fontName="Helvetica-Bold",
                   spaceBefore=8,  spaceAfter=3, leading=14),
        "body":s("body",fontSize=9,  textColor=C_BLACK, fontName="Helvetica",
                   spaceBefore=3,  spaceAfter=3, leading=14),
        "body_small": s("body_small", fontSize=8, textColor=C_LIGHT,
                          fontName="Helvetica", leading=12),
        "mono":s("mono",fontSize=8,  textColor=C_SLATE, fontName="Courier",
                   spaceBefore=2,  spaceAfter=2, leading=12),
        "label":s("label",fontSize=8, textColor=C_WHITE, fontName="Helvetica-Bold",
                    alignment=TA_CENTER),
        "toc_entry": s("toc_entry", fontSize=10, textColor=C_SLATE,
                         fontName="Helvetica", leading=18),
        "caption": s("caption", fontSize=8, textColor=C_LIGHT, fontName="Helvetica",
                       alignment=TA_CENTER, spaceBefore=2, spaceAfter=6),
    }

ST = build_styles()

# ── Helper flowables ─────────────────────────────────────────────────────────
def rule(color=C_BLUE, thickness=1):
    return HRFlowable(width="100%", thickness=thickness, color=color, spaceAfter=6, spaceBefore=4)

def sp(h=6):
    return Spacer(1, h)

def para(text, style="body"):
    return Paragraph(text, ST[style])

def section_header(text, color=C_NAVY):
    return KeepTogether([
        sp(8),
        Paragraph(text, ST["h1"]),
        HRFlowable(width="100%", thickness=2, color=color, spaceAfter=8, spaceBefore=2),
    ])

def sub_header(text):
    return Paragraph(text, ST["h2"])

def sub2_header(text):
    return Paragraph(text, ST["h3"])

def bullet(text):
    return Paragraph(f"<bullet>&bull;</bullet> {text}", ST["body"])

def code_block(lines):
    joined = "<br/>".join(lines)
    return Paragraph(joined, ST["mono"])

def badge(text, bg):
    data = [[Paragraph(text, ST["label"])]]
    t = Table(data, colWidths=[None])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), bg),
        ("ROUNDEDCORNERS", [4]),
        ("TOPPADDING",    (0,0), (-1,-1), 3),
        ("BOTTOMPADDING", (0,0), (-1,-1), 3),
        ("LEFTPADDING",   (0,0), (-1,-1), 8),
        ("RIGHTPADDING",  (0,0), (-1,-1), 8),
    ]))
    return t

class ColorBlock(Flowable):
    """Full-width coloured block for cover / callouts."""
    def __init__(self, height, color, content_flowables=None):
        super().__init__()
        self.block_height = height
        self.color = color
        self.content = content_flowables or []
    def wrap(self, aw, ah):
        self._aw = aw
        return aw, self.block_height
    def draw(self):
        self.canv.setFillColor(self.color)
        self.canv.rect(0, 0, self._aw, self.block_height, fill=1, stroke=0)


def mk_table(headers, rows, col_widths, row_colors=None, header_bg=C_SLATE):
    header_row = [Paragraph(f"<b>{h}</b>", ParagraphStyle(
        "th", fontSize=8, textColor=C_WHITE, fontName="Helvetica-Bold",
        alignment=TA_CENTER, leading=12)) for h in headers]
    table_data = [header_row]
    for r in rows:
        table_data.append([
            Paragraph(str(c), ParagraphStyle(
                "td", fontSize=8, textColor=C_BLACK, fontName="Helvetica", leading=12))
            for c in r
        ])
    t = Table(table_data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND",   (0,0), (-1,0),  header_bg),
        ("TEXTCOLOR",    (0,0), (-1,0),  C_WHITE),
        ("GRID",         (0,0), (-1,-1), 0.4, C_LIGHT),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_WHITE, C_PALE]),
        ("VALIGN",       (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",   (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0), (-1,-1), 4),
        ("LEFTPADDING",  (0,0), (-1,-1), 6),
        ("RIGHTPADDING", (0,0), (-1,-1), 6),
    ]
    if row_colors:
        for (row_idx, col_start, col_end, color) in row_colors:
            style.append(("BACKGROUND", (col_start, row_idx+1), (col_end, row_idx+1), color))
    t.setStyle(TableStyle(style))
    return t

# ── Content builders ─────────────────────────────────────────────────────────

def cover_page(story):
    story.append(ColorBlock(260, C_NAVY))
    story.append(Spacer(1, -260))
    story.append(sp(50))
    story.append(para("FORESIGNAL", "cover_title"))
    story.append(sp(8))
    story.append(para("Complete Codebase Architecture Report", "cover_sub"))
    story.append(sp(16))
    story.append(rule(C_CYAN, 1))
    story.append(sp(12))
    story.append(para("Backend · Frontend · Agent Pipeline · Data Layer · Integrations", "cover_meta"))
    story.append(sp(6))
    today = datetime.date.today().strftime("%B %d, %Y")
    story.append(para(f"Generated {today}  |  Claude Code Analysis", "cover_meta"))
    story.append(sp(60))
    story.append(PageBreak())


def toc(story):
    story.append(section_header("Table of Contents"))
    sections = [
        ("1", "Executive Summary"),
        ("2", "High-Level Service Map"),
        ("3", "Backend Architecture"),
        ("3.1", "FastAPI Application Layer"),
        ("3.2", "LangGraph Agent Pipeline"),
        ("3.3", "Celery Task Queue"),
        ("3.4", "Database Layer (PostgreSQL + pgvector)"),
        ("3.5", "Alembic Migrations"),
        ("4", "Frontend Architecture"),
        ("4.1", "Tech Stack"),
        ("4.2", "State Management"),
        ("4.3", "Routing & Pages"),
        ("4.4", "Component Hierarchy"),
        ("4.5", "API Client & Auth Flow"),
        ("5", "Data Storage & Retrieval Pipeline"),
        ("5.1", "Database Schema — All Tables"),
        ("5.2", "Signal Lifecycle & State Machine"),
        ("5.3", "Vector Embeddings (pgvector)"),
        ("5.4", "Celery Beat Schedule"),
        ("6", "API Surface — Full Endpoint Inventory"),
        ("7", "External Services & Integrations"),
        ("8", "Security Model"),
        ("9", "Infrastructure & Docker Compose"),
        ("10", "Configuration & Environment Variables"),
    ]
    for num, title in sections:
        dot = "." * max(2, 60 - len(num) - len(title))
        story.append(para(f"<b>{num}</b>  {title}", "toc_entry"))
    story.append(PageBreak())


def executive_summary(story):
    story.append(section_header("1. Executive Summary"))
    story.append(para(
        "Foresignal is a <b>community-signal-driven B2B sales automation platform</b>. "
        "It monitors Reddit and LinkedIn for buyers who are actively researching problems "
        "that Foresignal's customers solve, scores each signal using a multi-agent AI pipeline, "
        "generates a personalised outreach message, and queues the engagement for human review "
        "before delivery. The human-in-the-loop approval step is a deliberate design choice "
        "that differentiates it from fully autonomous outreach tools."
    ))
    story.append(sp(6))

    story.append(sub_header("Core Value Loop"))
    steps = [
        ("INGEST",   C_BLUE,   "Reddit/LinkedIn signals scraped via Apify on a scheduled Celery beat"),
        ("SCORE",    C_PURPLE, "LangGraph 6-node DAG: research → intent → scoring → strategy → message"),
        ("REVIEW",   C_AMBER,  "Sales rep approves or rejects queued engagement in the React UI"),
        ("DELIVER",  C_GREEN,  "Approved messages sent via Reddit PRAW comment/DM or SendGrid email"),
        ("LEARN",    C_CYAN,   "Outcomes fed back through learning_agent to refine scoring weights"),
    ]
    rows = [[s, Paragraph(desc, ST["body"])] for s, _, desc in steps]
    bg_colors = [(i, 0, 0, c) for i, (_, c, _) in enumerate(steps)]
    t = Table([[
        Paragraph(f"<b>{s}</b>", ParagraphStyle("st", fontSize=9, textColor=C_WHITE,
                    fontName="Helvetica-Bold", alignment=TA_CENTER)),
        Paragraph(desc, ST["body"])
    ] for s, _, desc in steps], colWidths=[55, 400])
    style = [
        ("VALIGN",       (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",   (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0), (-1,-1), 5),
        ("LEFTPADDING",  (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("GRID",         (0,0), (-1,-1), 0.3, C_LIGHT),
    ]
    for i, (_, c, _) in enumerate(steps):
        style.append(("BACKGROUND", (0,i), (0,i), c))
    t.setStyle(TableStyle(style))
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("Key Numbers"))
    stats = [
        ["Metric", "Value"],
        ["Backend language", "Python 3.12"],
        ["Frontend language", "TypeScript (React 18 + Vite)"],
        ["Database", "PostgreSQL 16 + pgvector extension"],
        ["LLM", "Anthropic Claude claude-3-5-sonnet-latest"],
        ["Agent framework", "LangGraph (LangChain)"],
        ["Task queue", "Celery 5 + Redis"],
        ["API framework", "FastAPI + Uvicorn"],
        ["ORM", "SQLAlchemy 2.0 async (asyncpg driver)"],
        ["DB migrations", "Alembic (2 migration files)"],
        ["Signal ingestion", "Apify (Reddit, LinkedIn, company sites)"],
        ["Outreach delivery", "Reddit PRAW + SendGrid"],
        ["Auth", "JWT (HS256) — 15 min access / 7 day refresh"],
        ["External integrations", "14 configured (6 active, 5 optional, 3 placeholder)"],
        ["Frontend state", "Zustand (auth) + TanStack Query (server state)"],
        ["Docker services", "6 (postgres, redis, backend, celery-worker, celery-beat, frontend)"],
    ]
    t = mk_table(stats[0], stats[1:], [160, 295], header_bg=C_SLATE)
    story.append(t)
    story.append(PageBreak())


def service_map(story):
    story.append(section_header("2. High-Level Service Map"))
    story.append(para(
        "All six Docker services communicate through a shared PostgreSQL database and Redis "
        "message broker. The frontend never touches the database directly — all reads/writes "
        "go through the FastAPI REST layer."
    ))
    story.append(sp(8))

    story.append(sub_header("Service Topology"))
    topo = [
        ["Service", "Image / Runtime", "Port", "Role", "Depends On"],
        ["postgres",       "postgres:16-alpine + pgvector", "5432", "Primary data store", "—"],
        ["redis",          "redis:7-alpine",                "6380", "Celery broker & result backend", "—"],
        ["backend",        "Python 3.12 / Uvicorn",         "8000", "FastAPI REST API + WebSocket", "postgres, redis"],
        ["celery-worker",  "Python 3.12 / Celery",          "—",    "Async task execution",          "postgres, redis, backend"],
        ["celery-beat",    "Python 3.12 / Celery beat",     "—",    "Cron-style task scheduler",     "redis"],
        ["frontend",       "Node 20 / Vite",                "3000", "React SPA (dev) / Nginx (prod)", "backend"],
    ]
    t = mk_table(topo[0], topo[1:], [80, 110, 40, 130, 95], header_bg=C_NAVY)
    story.append(t)
    story.append(sp(10))

    story.append(sub_header("Inter-Service Communication"))
    comms = [
        ["From", "To", "Protocol", "Purpose"],
        ["Frontend",       "Backend",        "HTTP/REST (Axios)",  "All data reads + mutations"],
        ["Frontend",       "Backend",        "WebSocket (future)", "Real-time signal notifications"],
        ["Celery-Beat",    "Redis",          "AMQP over Redis",    "Task scheduling"],
        ["Redis",          "Celery-Worker",  "AMQP over Redis",    "Task dispatch"],
        ["Celery-Worker",  "PostgreSQL",     "asyncpg (SQLAlchemy)", "Signal + engagement persistence"],
        ["Celery-Worker",  "Apify API",      "HTTPS REST",         "Reddit/LinkedIn scraping"],
        ["Celery-Worker",  "Anthropic API",  "HTTPS REST",         "LLM intent + message generation"],
        ["Backend",        "PostgreSQL",     "asyncpg (SQLAlchemy)", "API reads/writes"],
        ["Backend",        "Redis",          "redis-py",           "Cache + task result reads"],
        ["Celery-Worker",  "SendGrid API",   "HTTPS REST",         "Email delivery"],
        ["Celery-Worker",  "Reddit PRAW",    "OAuth2 + HTTPS",     "Comment/DM posting"],
    ]
    t = mk_table(comms[0], comms[1:], [90, 90, 110, 165], header_bg=C_SLATE)
    story.append(t)
    story.append(PageBreak())


def backend_arch(story):
    story.append(section_header("3. Backend Architecture"))
    story.append(para(
        "The backend is a <b>Python 3.12 FastAPI application</b> structured in strict layers. "
        "HTTP handlers are thin controllers that delegate all business logic to service classes. "
        "Services never import from api/ or tasks/. The agent pipeline runs exclusively inside "
        "Celery worker processes to avoid blocking the API event loop."
    ))

    # 3.1 FastAPI
    story.append(sub_header("3.1 FastAPI Application Layer"))
    story.append(para(
        "<b>Entry point:</b> <font face='Courier'>backend/app/main.py</font> — creates the FastAPI "
        "app, registers all routers under <font face='Courier'>/api/v1/</font>, applies middleware, "
        "and sets up the lifespan (DB connection pool init/teardown)."
    ))
    story.append(sp(4))
    layers = [
        ["Layer", "Directory", "Responsibility"],
        ["Routers (Controllers)", "app/api/v1/",    "HTTP handlers — validate input, call services, return responses"],
        ["Services",             "app/services/",   "Business logic — no HTTP, no raw SQL, no agent imports"],
        ["Models (ORM)",         "app/models/",     "SQLAlchemy declarative ORM classes; enums for state machines"],
        ["Schemas (Pydantic)",   "app/schemas/",    "Request/response models; input validation; serialisation"],
        ["Core",                 "app/core/",       "Config, DB session, LLM adapter, JWT, middleware, DI factories"],
        ["Agents",               "app/agents/",     "LangGraph pipeline nodes — called only from Celery tasks"],
        ["Tasks",                "app/tasks/",      "Celery task definitions — glue between scheduler and services/agents"],
        ["Integrations",         "app/integrations/","External API clients (Apify, SendGrid, HubSpot, etc.)"],
    ]
    t = mk_table(layers[0], layers[1:], [110, 95, 250], header_bg=C_BLUE)
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("Middleware Stack"))
    mw = [
        ("Request ID Injection", "Assigns a UUID to every request; propagated in response headers for tracing"),
        ("JSON Structured Logging", "All log lines are JSON with request_id, path, method, duration_ms"),
        ("CORS", "Dev: open (all origins). Prod: locked to FRONTEND_URL env var"),
        ("Rate Limiting (slowapi)", "100 req/min per user; 1000 req/hour global"),
        ("JWT Auth (dependency)", "Per-route FastAPI dependency — verifies HS256 JWT, injects current_user"),
    ]
    for name, desc in mw:
        story.append(para(f"<b>{name}</b> — {desc}"))
    story.append(sp(8))

    # 3.2 Agent pipeline
    story.append(sub_header("3.2 LangGraph Agent Pipeline"))
    story.append(para(
        "The pipeline is a <b>one-shot directed acyclic graph (DAG)</b> compiled by LangGraph. "
        "It runs synchronously inside a Celery worker task "
        "(<font face='Courier'>scoring_tasks.process_signal</font>) for each incoming signal. "
        "The compiled graph is cached and reused across task invocations."
    ))
    story.append(sp(4))

    story.append(sub2_header("Graph Topology"))
    story.append(code_block([
        "signal_node  →  research_node  →  intent_node  →  scoring_node  →  strategy_node",
        "                                                                         |",
        "                                                          score &lt; 20: END (ignore)",
        "                                                          score ≥ 20:  message_node → END",
    ]))
    story.append(sp(6))

    nodes = [
        ["Node", "File", "Inputs from State", "Outputs to State", "External Call"],
        ["signal_node",    "signal_agent.py",   "raw_signal dict",           "signal_id, platform, text, author", "DB read (Signal row)"],
        ["research_node",  "research_agent.py", "author, company_domain",    "linkedin_data, company_data",        "Apify (LinkedIn + site)"],
        ["intent_node",    "intent_agent.py",   "text, linkedin_data",       "intent_category, intent_confidence", "Anthropic Claude (classify)"],
        ["scoring_node",   "graph.py inline",   "icp_config, intent, author","icp_score, authority_score, revenue_potential, urgency_score, composite_score", "None"],
        ["strategy_node",  "graph.py inline",   "composite_score, intent",   "strategy (dm/comment/follow/ignore)", "None"],
        ["message_node",   "graph.py inline",   "strategy, text, scores",    "message_draft, message_subject",    "Anthropic Claude (generate)"],
    ]
    t = mk_table(nodes[0], nodes[1:], [68, 82, 95, 100, 110], header_bg=C_PURPLE)
    story.append(t)
    story.append(sp(8))

    story.append(sub2_header("Scoring Mathematics"))
    story.append(para("The <b>composite score</b> (0–100) is a weighted sum of five components:"))
    score_rows = [
        ["Component", "Weight", "Calculation Source", "Range"],
        ["ICP Match",         "25%", "scoring_service.calculate_icp_match() — keyword/industry match against org ICP config", "0–100"],
        ["Authority Score",   "15%", "scoring_service.calculate_authority_score() — account age, karma, subreddit authority",  "0–100"],
        ["Intent Score",      "30%", "intent_node LLM classification confidence mapped to 0–100",                               "0–100"],
        ["Urgency Score",     "15%", "scoring_service — time-sensitive keywords ('urgent', 'asap', 'this week')",              "0–100"],
        ["Revenue Potential", "15%", "scoring_service.calculate_revenue_potential() — company size + signals from LinkedIn",   "0–100"],
    ]
    t = mk_table(score_rows[0], score_rows[1:], [95, 40, 275, 45], header_bg=C_SLATE)
    story.append(t)
    story.append(sp(6))

    story.append(sub2_header("Strategy Decision Thresholds"))
    thresholds = [
        ["Strategy", "Condition", "Action"],
        ["dm",      "score ≥ 70  AND  intent ∈ {evaluating, comparing}", "Create Reddit DM or email engagement"],
        ["comment", "score ≥ 50  (any intent)",                          "Create Reddit public comment engagement"],
        ["follow",  "score ≥ 30  (any intent)",                          "Flag for CRM follow-up, no immediate message"],
        ["ignore",  "score < 20",                                        "Mark signal as IGNORED, no engagement created"],
    ]
    t = mk_table(thresholds[0], thresholds[1:], [65, 175, 215], header_bg=C_SLATE)
    story.append(t)
    story.append(sp(8))

    # 3.3 Celery
    story.append(sub_header("3.3 Celery Task Queue"))
    story.append(para(
        "Three task modules handle the full signal-to-revenue lifecycle. "
        "All tasks use <b>Redis</b> as both broker and result backend "
        "(URL: <font face='Courier'>redis://localhost:6380/0</font>)."
    ))
    story.append(sp(4))
    tasks = [
        ["Task", "Module", "Trigger", "Description"],
        ["ingest_reddit_signals",   "ingestion_tasks.py", "Celery Beat (every 30 min)", "Calls Apify scrape_reddit() → dedup → bulk insert signals → enqueue scoring"],
        ["process_signal",          "scoring_tasks.py",   "Chained from ingest or API replay", "Runs full LangGraph pipeline for one signal; writes SignalScore + Engagement rows"],
        ["send_engagement",         "engagement_tasks.py","API: PATCH /engagement/{id} approve", "Routes to Reddit PRAW or SendGrid based on action_type"],
        ["check_replies",           "engagement_tasks.py","Celery Beat (every 15 min)", "Polls Reddit for replies to sent comments; updates engagement state"],
        ["process_outcome",         "engagement_tasks.py","check_replies or webhook",   "Creates RevenueOutcome row; calls learning_agent to update scoring weights"],
        ["sync_crm",                "engagement_tasks.py","API: POST /crm/sync",        "Pushes contacts + opportunities to HubSpot or Salesforce"],
    ]
    t = mk_table(tasks[0], tasks[1:], [105, 90, 105, 155], header_bg=C_CYAN)
    story.append(t)
    story.append(sp(6))

    story.append(sub2_header("Beat Schedule"))
    beat = [
        ["Task", "Schedule", "Note"],
        ["ingest_reddit_signals", "Every 30 minutes", "Runs even if Apify token absent — falls back to demo signal"],
        ["check_replies",         "Every 15 minutes", "Only active when Reddit PRAW credentials are configured"],
    ]
    t = mk_table(beat[0], beat[1:], [155, 100, 200], header_bg=C_SLATE)
    story.append(t)
    story.append(sp(8))

    # 3.4 Database
    story.append(sub_header("3.4 Database Layer (PostgreSQL 16 + pgvector)"))
    story.append(para(
        "SQLAlchemy 2.0 async (asyncpg driver) for all ORM queries. "
        "The <font face='Courier'>pgvector</font> extension provides the "
        "<font face='Courier'>vector(1536)</font> column type used for embedding-based "
        "deduplication on the signals table. Connection pool: 5–20 connections, "
        "30-second timeout, pre-ping enabled."
    ))
    story.append(sp(4))
    story.append(sub2_header("Key ORM Model Files"))
    models = [
        ["Model File", "Classes / Enums"],
        ["models/signal.py",          "Signal, SignalStatus (new→scored→queued→executed→ignored)"],
        ["models/signal_score.py",    "SignalScore (icp, authority, intent, urgency, revenue, composite)"],
        ["models/engagement.py",      "Engagement, ActionType (reddit_comment/dm/email/linkedin), EngagementState (draft→approved→sent→replied→converted)"],
        ["models/organization.py",    "Organization — plan, icp_config (JSONB), scoring_weights (JSONB)"],
        ["models/user.py",            "User — email, hashed_password, role, org FK"],
        ["models/prospect.py",        "Prospect — author handle, company, LinkedIn URL, contact info"],
        ["models/revenue_outcome.py", "RevenueOutcome — deal_value, attribution_signal_id, stage"],
        ["models/playbook.py",        "Playbook — trigger_config (JSONB), action_config (JSONB)"],
    ]
    t = mk_table(models[0], models[1:], [140, 315], header_bg=C_GREEN)
    story.append(t)
    story.append(sp(6))

    story.append(sub2_header("Alembic Migrations"))
    migs = [
        ["Migration File", "Tables Created"],
        ["001_initial_schema.py", "organizations, users, signals, signal_scores, prospects, engagements, revenue_outcomes"],
        ["002_market_intelligence_layer.py", "signal_intelligence, playbooks, warm_paths, prospect_memory, reputation_capital"],
    ]
    t = mk_table(migs[0], migs[1:], [170, 285], header_bg=C_SLATE)
    story.append(t)
    story.append(PageBreak())


def frontend_arch(story):
    story.append(section_header("4. Frontend Architecture"))
    story.append(para(
        "A <b>React 18 + Vite + TypeScript</b> single-page application. "
        "All backend communication goes through a centralised Axios client with automatic "
        "JWT injection and token refresh. There is no server-side rendering."
    ))
    story.append(sp(6))

    story.append(sub_header("4.1 Tech Stack"))
    stack = [
        ["Library", "Version", "Role"],
        ["React",              "18",       "UI component tree"],
        ["TypeScript",         "5.x",      "Type safety across frontend"],
        ["Vite",               "5.x",      "Dev server + production bundler (ESBuild)"],
        ["React Router DOM",   "7",        "Client-side routing with protected routes"],
        ["TanStack Query",     "5",        "Server state: caching, background refetch, infinite scroll"],
        ["Zustand",            "4",        "Client state: auth tokens + current user (persisted to localStorage)"],
        ["Axios",              "1.x",      "HTTP client with interceptors"],
        ["Recharts",           "2.15.0",   "Revenue funnel + KPI charts"],
        ["React Hook Form",    "7.54.2",   "Form state management"],
        ["Zod",                "3.x",      "Schema validation (paired with React Hook Form)"],
        ["Lucide React",       "latest",   "Icon library"],
        ["Sonner",             "1.7.1",    "Toast notifications"],
        ["Tailwind CSS",       "3.x",      "Utility-first styling"],
    ]
    t = mk_table(stack[0], stack[1:], [120, 65, 270], header_bg=C_BLUE)
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("4.2 State Management"))
    story.append(para(
        "<b>Two complementary stores:</b>"
    ))
    story.append(bullet(
        "<b>Zustand authStore</b> (<font face='Courier'>stores/authStore.ts</font>) — "
        "holds JWT accessToken, refreshToken, current user object, and isAuthenticated flag. "
        "Persisted to localStorage; rehydrated on page load by the AuthBootstrap component."
    ))
    story.append(bullet(
        "<b>TanStack Query</b> — all server state (signals, engagements, analytics, intelligence). "
        "5-minute stale time, automatic background refetch on window focus. "
        "Mutations invalidate relevant query keys to keep UI consistent."
    ))
    story.append(sp(8))

    story.append(sub_header("4.3 Routing & Pages"))
    pages = [
        ["Route", "Page Component", "Purpose"],
        ["/login",        "LoginPage",        "Email/password login + Google OAuth button"],
        ["/signup",       "SignupPage",        "New account registration with Zod validation"],
        ["/",             "DashboardPage",     "KPI overview cards — signals ingested, conversion rate, pipeline revenue"],
        ["/signals",      "SignalsPage",       "Infinite-scroll signal feed; filter by status/score/platform"],
        ["/engagement",   "EngagementPage",   "Approval queue — message preview, approve/reject per item"],
        ["/intelligence", "IntelligencePage", "Market intelligence summary + exact source quote receipts"],
        ["/analytics",    "AnalyticsPage",    "Revenue funnel (Recharts), attribution breakdowns by signal/prospect/week"],
        ["/playbooks",    "PlaybooksPage",    "Create and manage trigger-action automation rules"],
        ["/network",      "NetworkPage",      "Warm path visualisation — prospect relationship graph"],
        ["/integrations", "IntegrationsPage", "Live health status for all configured external services"],
        ["/settings",     "SettingsPage",     "Org ICP config, scoring weight sliders"],
        ["/billing",      "BillingPage",      "Current plan details + monthly usage metrics"],
        ["/team",         "TeamPage",         "User list, invite by email, role assignment"],
    ]
    t = mk_table(pages[0], pages[1:], [80, 100, 275], header_bg=C_PURPLE)
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("4.4 Component Hierarchy"))
    story.append(code_block([
        "AppShell (layout/AppShell.tsx)",
        "  Sidebar — nav links to all pages",
        "  TopBar  — user menu, org switcher",
        "  &lt;Outlet /&gt; — page content",
        "    signals/",
        "      SignalFeed      — infinite scroll list (TanStack Query useInfiniteQuery)",
        "      SignalCard      — preview card with composite score badge + platform icon",
        "      SignalDetail    — expanded view: score component breakdown + source receipts",
        "    engagement/",
        "      EngagementQueue — paginated list of draft engagements awaiting approval",
        "      ApprovalCard    — single item: signal summary + generated message + action buttons",
        "      MessageEditor   — edit draft message before approval",
        "    analytics/",
        "      RevenueChart    — Recharts AreaChart (weekly revenue attribution)",
        "      FunnelChart     — Recharts FunnelChart (signal → engagement → meeting → deal)",
        "      KPICard         — numeric KPI with delta indicator",
        "    ui/               — shared design system",
        "      Button, Card, Badge, Dialog, Input, Select, Tooltip, Skeleton",
    ]))
    story.append(sp(8))

    story.append(sub_header("4.5 API Client & Auth Flow"))
    story.append(para(
        "<b>Axios base instance</b> (<font face='Courier'>api/client.ts</font>) — "
        "base URL from <font face='Courier'>VITE_API_URL</font> env var."
    ))
    story.append(para("<b>Two interceptors on every request:</b>"))
    story.append(bullet("Request: attach <font face='Courier'>Authorization: Bearer &lt;accessToken&gt;</font> from Zustand authStore"))
    story.append(bullet(
        "Response: on 401 → call POST /auth/refresh with refreshToken → "
        "if success: update tokens in store, retry original request; "
        "if fail: clear tokens, redirect to /login"
    ))
    story.append(sp(4))
    story.append(para("<b>API modules in api/:</b>"))
    api_mods = ["auth.ts", "signals.ts", "engagement.ts", "analytics.ts",
                "intelligence.ts", "crm.ts", "billing.ts", "settings.ts"]
    story.append(para("  " + "   |   ".join(api_mods), "mono"))
    story.append(PageBreak())


def data_pipeline(story):
    story.append(section_header("5. Data Storage & Retrieval Pipeline"))

    story.append(sub_header("5.1 Database Schema — All Tables"))
    story.append(para(
        "All tables live in the <b>public</b> schema. Multi-tenancy is enforced via "
        "<font face='Courier'>org_id</font> foreign key on every data table. "
        "Timestamps are UTC, stored as <font face='Courier'>TIMESTAMP WITH TIME ZONE</font>."
    ))
    story.append(sp(6))

    # Migration 001
    story.append(sub2_header("Migration 001 — Core Tables"))
    schema001 = [
        ["Table", "Key Columns", "Purpose"],
        ["organizations",    "id, name, plan, icp_config (JSONB), scoring_weights (JSONB), created_at",
                             "Multi-tenant root — all data scoped to an org"],
        ["users",            "id, org_id, email, hashed_password, role, is_active",
                             "Auth + RBAC — roles: owner, admin, member, viewer"],
        ["signals",          "id, org_id, platform, source_url, author_handle, text, dedup_hash (UNIQUE), embedding (vector 1536), status (enum), raw_data (JSONB), created_at",
                             "Raw intent signals ingested from Reddit/LinkedIn; dedup_hash prevents re-processing"],
        ["signal_scores",    "id, signal_id, icp_match_score, authority_score, intent_score, urgency_score, revenue_potential_score, composite_score, strategy, scoring_metadata (JSONB)",
                             "One row per signal — full scoring breakdown from pipeline"],
        ["prospects",        "id, org_id, author_handle, platform, company, linkedin_url, email, company_domain, enrichment_data (JSONB)",
                             "Enriched prospect profile — deduped by author_handle+platform+org_id"],
        ["engagements",      "id, signal_id, prospect_id, org_id, action_type (enum), state (enum), message_subject, message_body, approved_by, sent_at",
                             "One engagement per signal — tracks approval lifecycle and delivery"],
        ["revenue_outcomes", "id, engagement_id, org_id, deal_value, currency, stage, signal_attribution, closed_at",
                             "Revenue attribution — links closed deals back to originating signal"],
    ]
    t = mk_table(schema001[0], schema001[1:], [80, 185, 190], header_bg=C_SLATE)
    story.append(t)
    story.append(sp(6))

    # Migration 002
    story.append(sub2_header("Migration 002 — Market Intelligence Layer"))
    schema002 = [
        ["Table", "Key Columns", "Purpose"],
        ["signal_intelligence", "id, signal_id, org_id, insight_type, content, confidence, source_quote",
                                "Extracted intelligence from each signal; source_quote enables explainability receipts in UI"],
        ["playbooks",           "id, org_id, name, trigger_config (JSONB), action_config (JSONB), is_active",
                                "Trigger-action automation rules (e.g., competitor mention → auto-DM)"],
        ["warm_paths",          "id, org_id, from_prospect_id, to_prospect_id, relationship_type, strength_score",
                                "Prospect relationship graph — warm introduction paths; mirrors Neo4j graph in SQL"],
        ["prospect_memory",     "id, prospect_id, org_id, memory_type, content, embedding (vector 1536), created_at",
                                "Long-term prospect interaction memory; embeddings enable semantic search across history"],
        ["reputation_capital",  "id, org_id, platform, entity_handle, karma_score, trust_score, last_updated",
                                "Tracks sender reputation per platform to avoid account flags"],
    ]
    t = mk_table(schema002[0], schema002[1:], [95, 175, 185], header_bg=C_SLATE)
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("5.2 Signal Lifecycle & State Machine"))
    story.append(para(
        "Every signal row has a <b>status</b> column that tracks it through five states. "
        "Transitions are one-way and only advance forward."
    ))
    story.append(sp(4))
    story.append(code_block([
        "new  →  scored  →  queued  →  executed  →  (terminal)",
        "  ↘                                                   ",
        "   ignored  (composite_score &lt; 20 or strategy = ignore)   ",
    ]))
    story.append(sp(4))
    sm_rows = [
        ["State", "Set By", "Meaning"],
        ["new",       "signal_service.ingest_signal()",              "Signal ingested; awaiting pipeline run"],
        ["scored",    "scoring_tasks.process_signal() post-pipeline","Pipeline completed; score written to signal_scores"],
        ["queued",    "scoring_tasks — if strategy != ignore",       "Engagement row created; awaiting human approval"],
        ["executed",  "engagement_tasks.send_engagement()",         "Message sent; engagement state → sent"],
        ["ignored",   "scoring_node — if composite_score < 20",     "Below threshold; no engagement created"],
    ]
    t = mk_table(sm_rows[0], sm_rows[1:], [65, 175, 215], header_bg=C_AMBER)
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("5.3 Vector Embeddings (pgvector)"))
    story.append(bullet(
        "<b>signals.embedding</b> — vector(1536) generated by OpenAI "
        "text-embedding-ada-002 (or Anthropic equivalent) at ingest time. "
        "Used for cosine-similarity deduplication via <font face='Courier'>signal_service.py</font>."
    ))
    story.append(bullet(
        "<b>prospect_memory.embedding</b> — vector(1536) on each memory record. "
        "Enables semantic search over prospect history (e.g., 'what did they say about pricing?')."
    ))
    story.append(bullet(
        "Index type: <font face='Courier'>ivfflat</font> with cosine distance. "
        "Threshold for dedup: cosine similarity ≥ 0.92."
    ))
    story.append(sp(8))

    story.append(sub_header("5.4 Celery Beat Schedule"))
    story.append(para(
        "Defined in <font face='Courier'>backend/app/tasks/celery_app.py</font>. "
        "The schedule is persisted to "
        "<font face='Courier'>backend/celerybeat-schedule</font> (shelve file) between restarts."
    ))
    beat_rows = [
        ["Task Name", "Schedule", "Configurable?"],
        ["ingest_reddit_signals", "Every 30 minutes",  "No — hardcoded in beat config"],
        ["check_replies",         "Every 15 minutes",  "No — hardcoded in beat config"],
    ]
    t = mk_table(beat_rows[0], beat_rows[1:], [175, 110, 170], header_bg=C_SLATE)
    story.append(t)
    story.append(PageBreak())


def api_surface(story):
    story.append(section_header("6. API Surface — Full Endpoint Inventory"))
    story.append(para(
        "All endpoints are under <font face='Courier'>/api/v1/</font>. "
        "Authenticated endpoints require <font face='Courier'>Authorization: Bearer &lt;token&gt;</font>. "
        "The <font face='Courier'>current_user</font> dependency enforces JWT validation + org scoping on every route."
    ))
    story.append(sp(6))

    groups = [
        ("Authentication", C_GREEN, [
            ["POST", "/auth/register",         "Create account — email + password; returns tokens"],
            ["POST", "/auth/login",             "Login → access token (15 min) + refresh token (7 day)"],
            ["POST", "/auth/google/callback",   "Google OAuth callback → tokens"],
            ["POST", "/auth/refresh",           "Exchange refresh token for new access token"],
            ["GET",  "/auth/me",                "Current user profile + org details"],
        ]),
        ("Signals", C_BLUE, [
            ["GET",  "/signals",                "List signals; filters: status, platform, score_min, score_max, page, limit"],
            ["GET",  "/signals/{id}",           "Signal detail with score breakdown + intelligence receipts"],
            ["POST", "/signals/replay/{id}",    "Re-run agent pipeline on existing signal (admin only)"],
        ]),
        ("Scoring", C_PURPLE, [
            ["GET",  "/scoring/{signal_id}",    "Full score breakdown (all 5 components + composite + metadata)"],
            ["POST", "/scoring/replay",         "Batch replay scoring for array of signal_ids"],
        ]),
        ("Engagement", C_AMBER, [
            ["GET",  "/engagement",             "List engagements; filter by state (draft/approved/sent/replied/converted)"],
            ["POST", "/engagement",             "Create engagement from signal_id (overrides auto-created one)"],
            ["GET",  "/engagement/{id}",        "Engagement detail: message draft + signal + prospect + receipts"],
            ["PATCH","/engagement/{id}",        "Approve (triggers send_engagement task) or Reject engagement"],
        ]),
        ("Analytics", C_CYAN, [
            ["GET",  "/analytics/overview",     "KPIs: signals_ingested, engagement_rate, meetings_booked, pipeline_revenue"],
            ["GET",  "/analytics/funnel",       "Signal→engagement→meeting→deal counts (Recharts FunnelChart data)"],
            ["GET",  "/analytics/revenue",      "Attribution breakdown by signal, by week, by prospect"],
        ]),
        ("Intelligence", C_GREEN, [
            ["GET",  "/intelligence/overview",  "Aggregated market intelligence summary across recent signals"],
            ["GET",  "/intelligence/receipts",  "Per-signal intelligence with source_quote for UI receipts"],
        ]),
        ("CRM", C_RED, [
            ["POST", "/crm/sync",               "Trigger async CRM sync task (HubSpot or Salesforce based on config)"],
            ["GET",  "/crm/status",             "Latest sync job status + last_synced_at timestamp"],
        ]),
        ("Playbooks", C_PURPLE, [
            ["GET",  "/playbooks",              "List all playbooks for org"],
            ["POST", "/playbooks",              "Create new trigger-action playbook"],
            ["GET",  "/playbooks/{id}/runs",    "Execution history for a specific playbook"],
        ]),
        ("Other", C_SLATE, [
            ["GET",  "/network/overview",       "Warm paths + prospect relationship graph data"],
            ["GET",  "/billing/plan",           "Current plan (free/pro/enterprise) + monthly usage counters"],
            ["POST", "/billing/upgrade",        "Upgrade plan — stub (no Stripe integration yet)"],
            ["POST", "/admin/seed",             "Seed demo data for current org (admin only)"],
            ["GET",  "/integrations/status",    "Health check for all configured external integrations"],
            ["GET",  "/health",                 "Deep health: DB connection + Redis ping + versions"],
        ]),
    ]

    for group_name, color, endpoints in groups:
        story.append(sub_header(group_name))
        rows = [[method, path, desc] for method, path, desc in endpoints]
        method_style = {
            "GET":   C_GREEN,
            "POST":  C_BLUE,
            "PATCH": C_AMBER,
        }
        t = mk_table(["Method", "Path", "Description"], rows, [40, 155, 260])
        # colour method column
        ts_extra = []
        for i, (method, _, _) in enumerate(endpoints):
            bg = method_style.get(method, C_SLATE)
            ts_extra.append(("BACKGROUND", (0, i+1), (0, i+1), bg))
            ts_extra.append(("TEXTCOLOR", (0, i+1), (0, i+1), C_WHITE))
            ts_extra.append(("FONTNAME", (0, i+1), (0, i+1), "Helvetica-Bold"))
        t_style = t._tblStyle._cmds + ts_extra
        t.setStyle(TableStyle(t_style))
        story.append(t)
        story.append(sp(6))

    story.append(PageBreak())


def external_services(story):
    story.append(section_header("7. External Services & Integrations"))
    story.append(para(
        "All integrations follow a consistent pattern: an <font face='Courier'>is_configured()</font> "
        "method checks that the relevant env var is set and not a placeholder string. "
        "The system degrades gracefully — missing integrations show 'Coming Soon' in the UI "
        "and never crash the backend."
    ))
    story.append(sp(6))

    story.append(sub_header("Integration Status Matrix"))
    services = [
        # name, file, purpose, configured, functional, notes
        ["Anthropic Claude",  "core/llm.py",                   "LLM — intent classification + message generation",   "YES", "ACTIVE",     "claude-3-5-sonnet-latest; key validated"],
        ["Apify",             "integrations/apify_client.py",  "Web scraping — Reddit, LinkedIn, company sites",     "YES", "ACTIVE",     "3 actors; falls back to demo signal if actor fails"],
        ["SendGrid",          "integrations/sendgrid.py",       "Email outreach delivery",                            "YES", "ACTIVE",     "Key validated; sender domain needs verification"],
        ["Mem0",              "integrations/mem0_client.py",    "Long-term prospect memory persistence",              "YES", "ACTIVE",     "API key validated; DB table exists"],
        ["LangSmith",         "integrations/langsmith_client.py","LLM call tracing + evaluation",                   "YES", "ACTIVE",     "Project-scoped key; traces all LLM calls"],
        ["Cohere",            "integrations/cohere_client.py",  "NLP — reranking + embeddings fallback",             "YES", "ACTIVE",     "v1/embed works; v1/chat command model removed Sep 2025"],
        ["Braintrust",        "integrations/braintrust_client.py","Message quality offline evaluation",              "YES", "UNVERIFIED", "Key present; endpoint TBD"],
        ["Temporal",          "integrations/temporal_client.py","Durable workflow orchestration",                    "YES", "UNVERIFIED", "JWT valid (21 days remaining); gRPC only — DNS not reachable from local"],
        ["Calendly",          "integrations/calendly_client.py","Meeting scheduling from engagement",                "YES", "UNVERIFIED", "OAuth2 credentials present; needs user OAuth flow to activate"],
        ["Neo4j",             "integrations/neo4j_client.py",   "Prospect relationship knowledge graph",             "YES", "INACTIVE",   "Password set; Docker not running locally"],
        ["HubSpot",           "integrations/hubspot.py",        "CRM sync — contacts + opportunities",               "NO",  "NOT CONF",   "API key not in .env"],
        ["Salesforce",        "integrations/salesforce.py",     "CRM sync — contacts + opportunities",               "NO",  "NOT CONF",   "All Salesforce env vars absent"],
        ["Reddit PRAW",       "integrations/reddit.py",         "Post comment/DM after engagement approval",         "NO",  "NOT CONF",   "Client ID is placeholder 'your-reddit-client-id'"],
        ["Google OAuth",      "api/v1/auth.py",                 "Social sign-in alternative",                        "NO",  "NOT CONF",   "CLIENT_ID empty in .env"],
        ["Azure OpenAI",      "core/llm.py",                    "LLM fallback if Anthropic absent",                  "NO",  "NOT CONF",   "Not configured; Anthropic is primary"],
    ]

    status_color = {"ACTIVE": C_GREEN, "UNVERIFIED": C_AMBER, "INACTIVE": C_RED, "NOT CONF": C_LIGHT}
    conf_color   = {"YES": C_GREEN, "NO": C_RED}

    header = ["Service", "File", "Purpose", "Configured", "Status", "Notes"]
    rows = []
    color_cmds = []
    for i, (name, file, purpose, conf, status, notes) in enumerate(services):
        rows.append([name, file, purpose, conf, status, notes])
        ri = i + 1
        color_cmds.append(("BACKGROUND", (3, ri), (3, ri), conf_color.get(conf, C_LIGHT)))
        color_cmds.append(("TEXTCOLOR",  (3, ri), (3, ri), C_WHITE))
        color_cmds.append(("FONTNAME",   (3, ri), (3, ri), "Helvetica-Bold"))
        color_cmds.append(("BACKGROUND", (4, ri), (4, ri), status_color.get(status, C_LIGHT)))
        color_cmds.append(("TEXTCOLOR",  (4, ri), (4, ri), C_WHITE))
        color_cmds.append(("FONTNAME",   (4, ri), (4, ri), "Helvetica-Bold"))

    t = mk_table(header, rows, [75, 110, 110, 55, 55, 145])
    t_style = t._tblStyle._cmds + color_cmds
    t.setStyle(TableStyle(t_style))
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("Apify Integration Detail"))
    story.append(para(
        "Apify is the <b>primary ingestion mechanism</b>. Three actors are used:"
    ))
    apify = [
        ["Operation", "Actor ID", "Called By", "Output"],
        ["scrape_reddit()",          "spry_wholemeal/reddit-scraper",                       "ingestion_tasks.ingest_reddit_signals()", "List of signal dicts (title, body, author, subreddit, url, score, created_at)"],
        ["enrich_linkedin_profile()", "scrapepilot/linkedin-profile-scraper---no-login-public-data", "research_node in LangGraph",    "Name, headline, company, connections, location — public data only"],
        ["enrich_company_site()",     "apify/web-scraper",                                  "research_node in LangGraph",             "Page title, meta description, first 5000 chars of body text"],
    ]
    t = mk_table(apify[0], apify[1:], [95, 130, 100, 130], header_bg=C_CYAN)
    story.append(t)
    story.append(PageBreak())


def security_model(story):
    story.append(section_header("8. Security Model"))

    story.append(sub_header("Authentication & Authorisation"))
    story.append(bullet(
        "<b>JWT (HS256):</b> Access tokens expire in 15 minutes; refresh tokens in 7 days. "
        "Signed with <font face='Courier'>SECRET_KEY</font> env var (must be ≥32 chars). "
        "Implemented in <font face='Courier'>core/security.py</font> (python-jose + passlib bcrypt)."
    ))
    story.append(bullet(
        "<b>Multi-tenancy:</b> Every DB query filters by <font face='Courier'>org_id</font> "
        "extracted from the JWT claims. Cross-org data leakage is prevented at the ORM layer."
    ))
    story.append(bullet(
        "<b>RBAC:</b> Four roles — owner, admin, member, viewer. "
        "Admin-only routes: /admin/seed, /signals/replay, /scoring/replay."
    ))
    story.append(sp(6))

    story.append(sub_header("Transport & API Security"))
    sec_rows = [
        ["Control", "Implementation"],
        ["Rate limiting",      "slowapi — 100 req/min per authenticated user; 1000 req/hour global"],
        ["CORS",               "Dev: open. Prod: locked to FRONTEND_URL env var"],
        ["SQL injection",      "SQLAlchemy ORM with parameterized queries — no raw string interpolation"],
        ["API docs",           "Gated by ENABLE_API_DOCS=true env var — disabled in production"],
        ["Secret management",  "All secrets via env vars only; none logged, none hardcoded"],
        ["Password hashing",   "bcrypt via passlib with auto cost factor"],
        ["HTTPS",              "Enforced at reverse proxy (nginx) in production Docker config"],
    ]
    t = mk_table(sec_rows[0], sec_rows[1:], [120, 335], header_bg=C_RED)
    story.append(t)
    story.append(PageBreak())


def infrastructure(story):
    story.append(section_header("9. Infrastructure & Docker Compose"))
    story.append(para(
        "The full stack is defined in a single "
        "<font face='Courier'>docker-compose.yml</font> at the project root. "
        "Local development also supports running PostgreSQL natively (port 5432) "
        "and starting only the backend/frontend manually."
    ))
    story.append(sp(6))

    story.append(sub_header("Docker Services"))
    docker_rows = [
        ["Service", "Image", "Ports", "Volumes", "Key Env Vars"],
        ["postgres",      "postgres:16-alpine + pgvector extension installed at init",
                          "5432:5432", "pgdata volume (persistent)", "POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD"],
        ["redis",         "redis:7-alpine",
                          "6380:6379", "—", "—"],
        ["backend",       "Custom Dockerfile (Python 3.12-slim); runs docker-entrypoint.sh",
                          "8000:8000", "Source code (dev)", "DATABASE_URL, REDIS_URL, SECRET_KEY, ANTHROPIC_API_KEY, all integration keys"],
        ["celery-worker", "Same image as backend; command: celery -A app.tasks.celery_app worker",
                          "—", "Source code (dev)", "Same as backend"],
        ["celery-beat",   "Same image as backend; command: celery -A app.tasks.celery_app beat",
                          "—", "celerybeat-schedule file", "REDIS_URL"],
        ["frontend",      "Node 20-alpine (dev: vite dev; prod: nginx serving dist/)",
                          "3000:3000", "Source code (dev)", "VITE_API_URL"],
    ]
    t = mk_table(docker_rows[0], docker_rows[1:], [70, 145, 55, 65, 120], header_bg=C_NAVY)
    story.append(t)
    story.append(sp(8))

    story.append(sub_header("Startup Sequence (docker-entrypoint.sh)"))
    story.append(code_block([
        "1. Wait for PostgreSQL to accept connections (pg_isready loop)",
        "2. Run alembic upgrade head (applies pending migrations)",
        "3. Run seed_demo_data.py if SEED_DEMO_DATA=true (creates demo org + user)",
        "4. Start uvicorn on 0.0.0.0:8000 with --reload in dev mode",
    ]))
    story.append(sp(8))

    story.append(sub_header("Production Considerations"))
    story.append(bullet("Replace Vite dev server with Nginx serving the built <font face='Courier'>dist/</font> folder"))
    story.append(bullet("Set <font face='Courier'>ENABLE_API_DOCS=false</font> to hide /docs and /redoc"))
    story.append(bullet("Use a secrets manager (AWS Secrets Manager, Doppler) instead of .env files"))
    story.append(bullet("Add a reverse proxy (Nginx/Caddy) in front of uvicorn for TLS termination"))
    story.append(bullet("Consider running Celery workers with concurrency=4 and prefetch-multiplier=1"))
    story.append(bullet("Use PostgreSQL connection pooling (PgBouncer) for high concurrency"))
    story.append(PageBreak())


def config_section(story):
    story.append(section_header("10. Configuration & Environment Variables"))
    story.append(para(
        "All configuration is managed via Pydantic Settings in "
        "<font face='Courier'>backend/app/core/config.py</font>. "
        "Values are read from environment variables or a <font face='Courier'>.env</font> file. "
        "Sensible defaults are provided for non-secret values."
    ))
    story.append(sp(6))

    envvars = [
        # category, name, required, default, description
        ("Core",       "SECRET_KEY",              "YES", "—",                  "JWT signing key — must be ≥ 32 chars, random"),
        ("Core",       "DATABASE_URL",            "YES", "—",                  "asyncpg URL: postgresql+asyncpg://user:pass@host:port/db"),
        ("Core",       "REDIS_URL",               "YES", "—",                  "Redis URL: redis://host:port/db"),
        ("Core",       "ENVIRONMENT",             "NO",  "development",         "development | staging | production"),
        ("Core",       "ENABLE_API_DOCS",         "NO",  "true",               "Expose /docs and /redoc endpoints"),
        ("Core",       "FRONTEND_URL",            "NO",  "http://localhost:3000","CORS allowed origin in production"),
        ("LLM",        "ANTHROPIC_API_KEY",        "NO",  "—",                 "Primary LLM key (claude-3-5-sonnet-latest)"),
        ("LLM",        "ANTHROPIC_MODEL",          "NO",  "claude-3-5-sonnet-latest","Override model"),
        ("LLM",        "AZURE_OPENAI_API_KEY",     "NO",  "—",                 "Fallback LLM if Anthropic absent"),
        ("Apify",      "APIFY_API_TOKEN",          "NO",  "—",                 "Required for Reddit/LinkedIn scraping"),
        ("SendGrid",   "SENDGRID_API_KEY",         "NO",  "—",                 "Required for email outreach delivery"),
        ("SendGrid",   "SENDGRID_FROM_EMAIL",      "NO",  "—",                 "Verified sender email address"),
        ("Reddit",     "REDDIT_CLIENT_ID",         "NO",  "—",                 "Required for posting comments/DMs"),
        ("Reddit",     "REDDIT_CLIENT_SECRET",     "NO",  "—",                 "Required for posting comments/DMs"),
        ("Reddit",     "REDDIT_USER_AGENT",        "NO",  "Foresignal/1.0",     "AsyncPRAW user agent string"),
        ("Google",     "GOOGLE_CLIENT_ID",         "NO",  "—",                 "Required for Google OAuth sign-in"),
        ("Google",     "GOOGLE_CLIENT_SECRET",     "NO",  "—",                 "Required for Google OAuth sign-in"),
        ("Neo4j",      "NEO4J_URI",                "NO",  "—",                 "Bolt URI for relationship graph"),
        ("Neo4j",      "NEO4J_USERNAME",           "NO",  "neo4j",             "Neo4j database user"),
        ("Neo4j",      "NEO4J_PASSWORD",           "NO",  "—",                 "Neo4j password"),
        ("Mem0",       "MEM0_API_KEY",             "NO",  "—",                 "Prospect long-term memory API"),
        ("LangSmith",  "LANGCHAIN_API_KEY",         "NO",  "—",                "LLM tracing via LangSmith"),
        ("Temporal",   "TEMPORAL_ADDRESS",          "NO",  "—",                "Temporal cloud gRPC endpoint"),
        ("Temporal",   "TEMPORAL_NAMESPACE",        "NO",  "—",                "Temporal namespace"),
        ("Temporal",   "TEMPORAL_API_KEY",          "NO",  "—",                "Temporal API key (JWT)"),
        ("Calendly",   "CALENDLY_CLIENT_ID",        "NO",  "—",                "OAuth2 client ID for meeting scheduling"),
        ("Calendly",   "CALENDLY_CLIENT_SECRET",    "NO",  "—",                "OAuth2 client secret"),
        ("Cohere",     "COHERE_API_KEY",            "NO",  "—",                "NLP reranking + embeddings"),
        ("Braintrust", "BRAINTRUST_API_KEY",        "NO",  "—",                "Offline message quality evaluation"),
        ("HubSpot",    "HUBSPOT_API_KEY",           "NO",  "—",                "CRM sync — contacts + opportunities"),
        ("Salesforce", "SALESFORCE_USERNAME",       "NO",  "—",                "Salesforce login"),
        ("Salesforce", "SALESFORCE_PASSWORD",       "NO",  "—",                "Salesforce login password"),
        ("Salesforce", "SALESFORCE_SECURITY_TOKEN", "NO",  "—",                "Salesforce security token"),
        ("Demo",       "SEED_DEMO_DATA",            "NO",  "false",            "Seed demo org/user on startup"),
    ]

    header = ["Category", "Variable", "Required", "Default", "Description"]
    rows = [[cat, name, req, default, desc] for cat, name, req, default, desc in envvars]
    req_colors = []
    for i, (cat, name, req, default, desc) in enumerate(envvars):
        if req == "YES":
            req_colors.append((i, 2, 2, C_RED))
    t = mk_table(header, rows, [55, 140, 50, 80, 130], row_colors=req_colors, header_bg=C_SLATE)
    story.append(t)

# ── Build PDF ────────────────────────────────────────────────────────────────

def build():
    doc = SimpleDocTemplate(
        OUTPUT,
        pagesize=A4,
        leftMargin=18*mm, rightMargin=18*mm,
        topMargin=18*mm,  bottomMargin=18*mm,
        title="Foresignal Architecture Report",
        author="Claude Code",
    )
    story = []
    cover_page(story)
    toc(story)
    executive_summary(story)
    service_map(story)
    backend_arch(story)
    frontend_arch(story)
    data_pipeline(story)
    api_surface(story)
    external_services(story)
    security_model(story)
    infrastructure(story)
    config_section(story)
    doc.build(story)
    print(f"PDF generated: {OUTPUT}")

if __name__ == "__main__":
    build()
