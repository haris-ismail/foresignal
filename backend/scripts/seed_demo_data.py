"""
Seed demo data for Foresignal.

Run from the backend directory:
    python scripts/seed_demo_data.py
"""

import hashlib
import json
import random
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from passlib.context import CryptContext
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# ---------------------------------------------------------------------------
# Database connection (convert asyncpg URL to psycopg2)
# ---------------------------------------------------------------------------

DATABASE_URL_ASYNC = "postgresql+asyncpg://foresignal:foresignal_dev@localhost:5432/foresignal"

# Try loading from .env via the app settings, fall back to default
try:
    sys.path.insert(0, ".")
    from app.core.config import settings

    DATABASE_URL_ASYNC = settings.DATABASE_URL
except Exception:
    pass

DATABASE_URL_SYNC = DATABASE_URL_ASYNC.replace(
    "postgresql+asyncpg", "postgresql+psycopg2"
)

engine = create_engine(DATABASE_URL_SYNC, echo=False)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ---------------------------------------------------------------------------
# Deterministic UUIDs so re-runs are idempotent
# ---------------------------------------------------------------------------

ORG_ID = uuid.uuid5(uuid.NAMESPACE_DNS, "foresignal-demo-org")
USER_ID = uuid.uuid5(uuid.NAMESPACE_DNS, "foresignal-demo-user")

# ---------------------------------------------------------------------------
# Realistic content pools
# ---------------------------------------------------------------------------

REDDIT_SUBREDDITS = [
    "r/SaaS",
    "r/salesforce",
    "r/startups",
    "r/B2BSales",
    "r/Entrepreneur",
    "r/smallbusiness",
    "r/sales",
    "r/CRM",
    "r/projectmanagement",
    "r/productivity",
]

REDDIT_AUTHORS = [
    "saas_founder_2025",
    "b2b_growth_hacker",
    "startup_cto",
    "enterprise_buyer",
    "revops_lead",
    "product_marketer",
    "sdr_grinder",
    "sales_vp_west",
    "cloud_engineer_42",
    "cmo_at_scale",
    "devtools_enthusiast",
    "vp_of_sales_east",
    "tech_procurement_mgr",
    "series_a_founder",
    "marketing_ops_dir",
]

LINKEDIN_AUTHORS = [
    "sarah-chen-sales",
    "mike-r-johnson",
    "priya-kumar-rev",
    "james-wu-cro",
    "amanda-foster-vp",
    "rajesh-patel-founder",
    "karen-davis-ops",
    "david-martinez-ceo",
    "lisa-park-head-of-sales",
    "tom-nguyen-sdr-lead",
]

EVALUATING_CONTENT = [
    "We're evaluating CRM solutions for our 50-person sales team. Currently using spreadsheets "
    "and it's becoming unmanageable. Need something with pipeline tracking, automated follow-ups, "
    "and good reporting. Budget is around $2k/mo. Has anyone tried HubSpot vs Salesforce for a "
    "team this size?",
    "Looking for a sales intelligence platform that can identify buying signals on social media. "
    "Our SDR team spends too much time manually scanning Reddit and LinkedIn for prospects. "
    "Would love something that uses AI to surface high-intent conversations automatically.",
    "Our team is evaluating sales engagement tools to replace our current outbound stack. We need "
    "something that integrates with Salesforce, supports multi-channel sequences, and has good "
    "analytics. Considering Outreach, Salesloft, and Apollo. Any recommendations?",
    "We're a Series B startup looking to upgrade our revenue intelligence stack. Currently using "
    "Gong for call recording but need better pipeline forecasting and deal inspection. Has anyone "
    "evaluated Clari or Aviso? Looking for real user experiences.",
    "Searching for a lead scoring solution that actually works. We've tried basic HubSpot scoring "
    "and it's not cutting it. Need something that incorporates intent data, firmographic fit, "
    "and engagement signals. ML-based preferred. Budget is flexible for the right tool.",
    "Starting to evaluate project management tools for our cross-functional revenue team. We need "
    "something that can handle sprint planning for engineering and deal tracking for sales in the "
    "same workspace. Considering Asana, Monday, and Notion.",
    "We need a proper sales automation platform. Currently our SDRs are doing everything manually - "
    "LinkedIn outreach, email sequences, follow-ups. Looking for something that can handle "
    "multi-channel cadences with personalization. Must integrate with our Salesforce instance.",
    "Looking into conversation intelligence platforms. Our sales managers need better visibility "
    "into deal calls without sitting in on every meeting. Key requirements: auto-recording, "
    "keyword tracking, and coaching insights. Evaluating Gong, Chorus, and Fireflies.",
    "Our VP of Sales wants to implement a revenue operations platform to unify our sales, "
    "marketing, and CS data. We're drowning in disconnected tools. Has anyone consolidated "
    "their stack with something like LeanData or Openprise?",
    "Evaluating intent data providers for our ABM program. We're considering Bombora, G2 buyer "
    "intent, and 6sense. Need something that integrates with our Marketo and Salesforce setup. "
    "Any real-world experiences with accuracy and ROI?",
]

COMPLAINING_CONTENT = [
    "Honestly frustrated with our current CRM. Salesforce is powerful but the admin overhead is "
    "killing us. We spend more time configuring workflows than actually selling. Our team of 30 "
    "SDRs needs something simpler but still enterprise-grade.",
    "Our sales engagement tool just doubled their pricing and removed features we depend on. "
    "Classic bait and switch. Looking for alternatives that won't pull this in a year. "
    "Need reliable email sequencing and LinkedIn integration.",
    "Anyone else tired of sales tools that promise AI but deliver basic keyword matching? "
    "We paid $3k/mo for a 'smart' lead scoring tool that was basically just a glorified "
    "spreadsheet filter. Need something that actually uses machine learning.",
    "The reporting in our CRM is absolutely terrible. I can't get a simple forecast report "
    "without exporting to Excel and spending 2 hours manipulating data. There has to be a "
    "better way for a 200-person sales org to get real-time pipeline visibility.",
    "We're paying $50k/year for a sales intelligence platform and the data quality is atrocious. "
    "Half the contacts have wrong emails, phone numbers are outdated, and company data is months "
    "behind. Seriously considering switching providers.",
    "Just lost a major deal because our outreach tool sent a follow-up to a prospect who had "
    "already replied. The automation is supposed to be smart enough to detect replies. "
    "This is embarrassing for a tool costing us $2k/month.",
    "Our entire sales team is revolting against the new CRM we rolled out 3 months ago. "
    "Adoption is at 30% and dropping. The UX is so clunky that reps prefer using their personal "
    "spreadsheets. Management is starting to question the $100k investment.",
    "The integration between our marketing automation and CRM is constantly breaking. "
    "Leads are falling through the cracks and our MQL to SQL conversion rate has dropped 40% "
    "since we switched platforms. Anyone dealt with similar integration nightmares?",
]

COMPARING_CONTENT = [
    "We've narrowed our CRM search to HubSpot Sales Hub Enterprise vs Salesforce Professional. "
    "Team of 75 reps, mostly outbound B2B SaaS sales. HubSpot seems easier to use but wondering "
    "if we'll outgrow it. Salesforce has more features but the implementation cost is 3x.",
    "Comparing Outreach vs Salesloft for our SDR team of 20. Both seem similar on paper. "
    "Key priorities: deliverability, LinkedIn integration, and analytics. We're a mid-market "
    "B2B SaaS company selling to VPs and C-suite. Any strong opinions?",
    "Apollo.io vs ZoomInfo vs Lusha - which one has the best data quality for B2B SaaS contacts? "
    "We're specifically targeting VP-level decision makers at companies with 200-2000 employees. "
    "Data freshness and email accuracy are our top priorities.",
    "6sense vs Demandbase for our ABM program. We're a $30M ARR B2B SaaS company targeting "
    "enterprise accounts. Need intent data, account scoring, and orchestration capabilities. "
    "Which one gives better ROI for a team that's new to ABM?",
    "Gong vs Chorus vs Fireflies for conversation intelligence. We have a team of 40 AEs doing "
    "mostly Zoom-based demos. Need strong analytics, deal intelligence, and coaching features. "
    "Budget is a consideration - Gong seems pricey but most recommended.",
    "Looking at Clari vs InsightSquared vs Aviso for revenue forecasting. Our current process "
    "is reps guessing in Salesforce and managers applying a haircut. Need something data-driven "
    "that can give us real pipeline visibility.",
    "Comparing Drift vs Intercom vs Qualified for our website chat and ABM plays. We get about "
    "5,000 unique visitors/month to our pricing page and want to convert more of them into demos. "
    "Which one has the best ABM routing and rep alerting?",
]

PLANNING_CONTENT = [
    "We're planning to build out our sales tech stack from scratch. Series A, $5M raised, "
    "first 3 sales hires starting next month. Need to figure out CRM, email sequencing, "
    "and prospecting tools. Total budget around $1500/mo to start. What's the optimal starter stack?",
    "Q3 initiative: overhaul our entire outbound motion. Moving from spray-and-pray cold email "
    "to a signal-based approach. Looking into social selling tools, intent data providers, "
    "and AI-powered personalization. Anyone made this transition successfully?",
    "Our board is pushing us to implement proper revenue operations by end of year. We currently "
    "have Salesforce, Outreach, and Marketo but they're barely integrated. Planning to hire a "
    "RevOps lead and invest in tooling. What should be our first priority?",
    "Planning our 2026 sales tech budget. Currently spending $180k/year across 12 different "
    "tools and I know there's massive overlap. Want to consolidate to maybe 6-7 core tools. "
    "Has anyone done a successful sales tool audit and consolidation?",
    "We're launching a PLG motion alongside our existing sales-led approach. Need to think about "
    "how to identify product-qualified leads, route them to sales, and track the hybrid funnel. "
    "Any recommendations on tools that handle both PLG and sales-led well?",
    "Starting to plan our move upmarket. Currently selling to SMBs ($5-15k ACV) and want to "
    "start targeting mid-market ($50-100k deals). Need to rethink our entire sales approach, "
    "tooling, and team structure. Where should we start?",
    "Mapping out our international expansion sales strategy. Opening EMEA next quarter and need "
    "to think about GDPR-compliant prospecting tools, data providers with European coverage, "
    "and how to handle multi-currency in our CRM.",
    "Redesigning our lead qualification process. Current MQL criteria are useless - marketing "
    "passes hundreds of leads monthly and sales converts less than 2%. Planning to implement "
    "a proper scoring model based on intent signals and fit criteria.",
    "We're building a customer health score for our CS team and want to tie it into our sales "
    "expansion motion. Need a platform that can aggregate usage data, support tickets, and "
    "NPS scores to predict expansion and churn.",
    "Planning to automate our entire post-demo follow-up sequence. Currently our AEs spend "
    "3-4 hours per week on manual follow-ups. Want to use AI to generate personalized "
    "follow-up emails based on call transcripts and demo notes.",
]

GENERAL_CONTENT = [
    "What's the average quota attainment for B2B SaaS SDRs in 2026? We're seeing about 65% "
    "across our team and wondering if that's normal or if we need to adjust targets.",
    "How do you all handle the handoff from SDR to AE? We keep losing deals in the transition. "
    "Looking for best practices on warm handoff processes and tools that facilitate this.",
    "What metrics do you track for your outbound SDR team? Beyond meetings booked, I mean. "
    "Trying to build a more comprehensive dashboard that captures leading indicators.",
    "Has anyone successfully implemented a social selling program? Our leadership is skeptical "
    "about ROI from LinkedIn. Would love to see some data or case studies.",
    "What's the best approach to territory planning for a B2B SaaS company? We're growing fast "
    "and keep running into rep overlap and account ownership disputes.",
    "How are people handling buyer intent data in their daily workflows? We purchased an intent "
    "data subscription but our SDRs don't really know how to act on the signals effectively.",
    "What's a reasonable response time SLA for inbound demo requests? We're currently averaging "
    "4 hours and I feel like that's too slow for competitive B2B SaaS deals.",
    "Anyone using AI for sales call coaching? Not just recording and transcription, but actual "
    "real-time coaching during calls. Curious about effectiveness and rep adoption.",
    "How do you structure comp plans for SDRs who generate both inbound and outbound pipeline? "
    "Trying to avoid the incentive to cherry-pick easy inbound leads.",
    "What's the typical sales cycle length for $50k+ B2B SaaS deals? We're averaging 90 days "
    "and our board thinks we should be able to compress this to 60.",
]

NOISE_CONTENT = [
    "Just saw a funny meme about sales teams on LinkedIn. The one where the SDR is celebrating "
    "a meeting booked and the AE is asking for a different type of lead. So relatable lol.",
    "Does anyone know a good restaurant near the Salesforce Tower in SF? Taking a prospect to "
    "lunch next week and want to make a good impression.",
    "Happy Friday everyone! What are your plans for the weekend? I'm finally taking a break "
    "from pipeline reviews and going hiking.",
    "Can someone explain what a reverse trial is? Keep seeing this term on SaaS Twitter and "
    "I'm too embarrassed to ask at this point.",
    "Looking for a good podcast about sales leadership. Already listen to Revenue Builders and "
    "The Sales Hacker Podcast. Any other recommendations?",
]

ENGAGEMENT_MESSAGES = [
    "Hey! I noticed you're evaluating tools for your sales team. We built Foresignal specifically "
    "to help B2B SaaS teams identify and act on buying signals from social platforms. Would love "
    "to show you how we could help streamline your SDR workflow. Open to a quick 15-min chat?",
    "Sounds like you're dealing with a common pain point - the signal-to-noise ratio in outbound "
    "prospecting. Foresignal uses AI to surface high-intent conversations and auto-generate "
    "personalized outreach. Happy to share how teams similar to yours have cut prospecting time by 60%.",
    "I hear your frustration with manual social selling. Our platform monitors Reddit and LinkedIn "
    "for buying signals relevant to your ICP and scores them automatically. No more hours of "
    "manual scanning. Would a demo be helpful?",
    "Great question about intent data in daily workflows. We've been working on exactly this "
    "problem at Foresignal - turning raw social signals into actionable sales intelligence. "
    "I'd love to share some insights from our customers who've cracked this.",
    "Saw your post about evaluating revenue intelligence tools. Foresignal takes a unique approach "
    "by combining social listening with AI-powered scoring and automated engagement. We've helped "
    "companies like yours increase pipeline by 40%. Worth exploring?",
    "Your pain point about lead scoring resonates with a lot of our customers. Most tools just "
    "do basic demographic scoring. Foresignal incorporates real-time intent signals from social "
    "conversations. Would you be open to seeing how it works?",
    "I feel your pain on CRM data quality. One thing we've found helpful is enriching contact "
    "records with social signal data - it gives you real-time context about what prospects "
    "actually care about. Happy to show you how this works in practice.",
    "That's a great comparison you're doing. Before you decide, it might be worth looking at "
    "how social signal intelligence can complement whichever tool you choose. Our customers "
    "typically see 30-50% more qualified meetings from adding this layer.",
    "Moving to signal-based outbound is a great strategy. We've helped several teams make that "
    "transition. The key is having good signal detection and scoring. Would love to chat about "
    "what's worked for similar-sized teams.",
    "Consolidating your tech stack is smart. One approach we've seen work well is using a "
    "signal intelligence layer that feeds your existing CRM and engagement tools rather than "
    "replacing them. Might help you get more value from what you already have.",
]

INTENT_CLASSES = [
    "evaluating",
    "complaining",
    "comparing",
    "planning",
    "general",
    "noise",
]
BUYING_STAGES = ["research", "evaluation", "decision", "awareness", "unaware"]
PAIN_POINTS = [
    "Manual prospecting is too time-consuming",
    "CRM data quality is poor",
    "Lead scoring is inaccurate",
    "Sales and marketing misalignment",
    "Pipeline visibility is lacking",
    "Outbound conversion rates are low",
    "Too many disconnected tools",
    "Can't identify buying intent early enough",
    "SDR ramp time is too long",
    "Forecast accuracy is unreliable",
]

COMPANIES = [
    "TechNova Inc.",
    "CloudScale Solutions",
    "DataPipe Labs",
    "GrowthForge",
    "PipelineIQ",
    "SignalStack",
    "RevBoost",
    "ProspectAI",
    "FunnelWorks",
    "DealFlow Analytics",
    "ScaleOps",
    "SalesPath",
    "LeadGenix",
    "InboxPro",
    "CloserHQ",
    None,
    None,
    None,
    None,
    None,  # Some have no company
]


def dedup_hash(platform: str, url: str) -> str:
    return hashlib.sha256(f"{platform}:{url}".encode()).hexdigest()


def random_ts(days_ago_max: int = 7) -> datetime:
    offset = random.uniform(0, days_ago_max * 24 * 3600)
    return datetime.now(timezone.utc) - timedelta(seconds=offset)


def build_signals(org_id: uuid.UUID) -> list[dict]:
    """Build 50 realistic signals."""
    signals = []

    # Content pools mapped to intent class
    content_pools = {
        "evaluating": EVALUATING_CONTENT,
        "complaining": COMPLAINING_CONTENT,
        "comparing": COMPARING_CONTENT,
        "planning": PLANNING_CONTENT,
        "general": GENERAL_CONTENT,
        "noise": NOISE_CONTENT,
    }
    # How many per class
    class_counts = {
        "evaluating": 10,
        "complaining": 8,
        "comparing": 7,
        "planning": 10,
        "general": 10,
        "noise": 5,
    }
    # Status distribution: new(20), scored(15), queued(5), executed(5), ignored(5)
    status_pool = (
        ["new"] * 20
        + ["scored"] * 15
        + ["queued"] * 5
        + ["executed"] * 5
        + ["ignored"] * 5
    )
    random.shuffle(status_pool)

    idx = 0
    for intent_class, count in class_counts.items():
        pool = content_pools[intent_class]
        for i in range(count):
            is_reddit = idx < 35  # ~70% Reddit
            platform = "reddit" if is_reddit else "linkedin"
            content = pool[i % len(pool)]

            signal_id = uuid.uuid4()
            author = (
                random.choice(REDDIT_AUTHORS)
                if is_reddit
                else random.choice(LINKEDIN_AUTHORS)
            )
            subreddit = random.choice(REDDIT_SUBREDDITS) if is_reddit else None
            url = (
                f"https://reddit.com/{subreddit}/comments/{uuid.uuid4().hex[:8]}"
                if is_reddit
                else f"https://linkedin.com/feed/update/urn:li:activity:{random.randint(7000000000000000000, 7099999999999999999)}"
            )
            source_ts = random_ts(7)

            platform_metadata = {}
            if is_reddit:
                platform_metadata = {
                    "subreddit": subreddit,
                    "score": random.randint(1, 350),
                    "num_comments": random.randint(0, 85),
                    "upvote_ratio": round(random.uniform(0.55, 0.99), 2),
                    "post_flair": random.choice(
                        ["Question", "Discussion", "Tool Recommendation", None]
                    ),
                }
            else:
                platform_metadata = {
                    "likes": random.randint(5, 500),
                    "comments": random.randint(2, 60),
                    "reposts": random.randint(0, 30),
                    "author_headline": random.choice(
                        [
                            "VP of Sales at TechNova",
                            "Head of Revenue Operations",
                            "Founder & CEO",
                            "Director of Sales Development",
                            "CRO | B2B SaaS Growth",
                        ]
                    ),
                    "author_connections": random.choice(["500+", "1000+", "2500+"]),
                }

            status = status_pool[idx]

            signals.append(
                {
                    "signal_id": signal_id,
                    "org_id": org_id,
                    "platform": platform,
                    "content": content,
                    "url": url,
                    "author_handle": author,
                    "author_role": random.choice(
                        [
                            "VP Sales",
                            "Head of Revenue",
                            "CTO",
                            "SDR Manager",
                            "Founder",
                            "Director of Ops",
                            None,
                            None,
                        ]
                    ),
                    "company": random.choice(COMPANIES),
                    "engagement_context": random.choice(["post", "comment"]),
                    "platform_metadata": platform_metadata,
                    "source_timestamp": source_ts,
                    "ingestion_timestamp": source_ts
                    + timedelta(minutes=random.randint(1, 30)),
                    "dedup_hash": dedup_hash(platform, url),
                    "status": status,
                    "created_at": source_ts + timedelta(minutes=random.randint(1, 30)),
                    "_intent_class": intent_class,
                }
            )
            idx += 1

    return signals


def build_scores(signals: list[dict], org_id: uuid.UUID) -> list[dict]:
    """Build signal scores for scored/queued/executed signals (30 total)."""
    scoreable = [s for s in signals if s["status"] in ("scored", "queued", "executed")]
    scores = []
    for s in scoreable:
        intent_class = s["_intent_class"]
        # Higher scores for evaluating/comparing, lower for noise/general
        base = {
            "evaluating": random.uniform(60, 95),
            "complaining": random.uniform(45, 80),
            "comparing": random.uniform(55, 90),
            "planning": random.uniform(50, 85),
            "general": random.uniform(15, 55),
            "noise": random.uniform(10, 30),
        }[intent_class]

        icp_match = round(random.uniform(0.3, 1.0), 2)
        authority = round(random.uniform(0.2, 1.0), 2)
        intent_prob = round(random.uniform(0.3, 1.0), 2)
        urgency = round(random.uniform(0.1, 1.0), 2)
        revenue = round(random.uniform(0.2, 1.0), 2)
        composite = round(base, 1)

        buying_stage = {
            "evaluating": "evaluation",
            "complaining": "evaluation",
            "comparing": "decision",
            "planning": "research",
            "general": "awareness",
            "noise": "unaware",
        }[intent_class]

        scores.append(
            {
                "score_id": uuid.uuid4(),
                "signal_id": s["signal_id"],
                "org_id": org_id,
                "icp_match_score": icp_match,
                "authority_score": authority,
                "intent_probability": intent_prob,
                "urgency_weight": urgency,
                "revenue_potential": revenue,
                "composite_score": composite,
                "feature_snapshot": {
                    "icp_match": icp_match,
                    "authority": authority,
                    "intent": intent_prob,
                    "urgency": urgency,
                    "revenue": revenue,
                    "platform": s["platform"],
                    "has_company": s["company"] is not None,
                    "content_length": len(s["content"]),
                },
                "llm_extraction": {
                    "intent_class": intent_class,
                    "pain_point": random.choice(PAIN_POINTS),
                    "buying_stage": buying_stage,
                    "keywords": random.sample(
                        [
                            "CRM",
                            "sales automation",
                            "pipeline",
                            "SDR",
                            "outbound",
                            "lead scoring",
                            "intent data",
                            "revenue ops",
                            "ABM",
                            "sales engagement",
                            "forecasting",
                            "social selling",
                        ],
                        k=random.randint(2, 5),
                    ),
                    "sentiment": random.choice(["negative", "neutral", "positive"]),
                    "confidence": round(random.uniform(0.7, 0.99), 2),
                },
                "model_version": "v1.0.0-gpt4o",
                "scored_at": s["created_at"] + timedelta(minutes=random.randint(1, 10)),
            }
        )
    return scores


def build_engagements(
    signals: list[dict], org_id: uuid.UUID, user_id: uuid.UUID
) -> list[dict]:
    """Build 10 engagements for queued/executed signals."""
    eligible = [s for s in signals if s["status"] in ("queued", "executed")]
    # We need 10, pad from scored if necessary
    if len(eligible) < 10:
        extra = [s for s in signals if s["status"] == "scored"]
        eligible.extend(extra[: 10 - len(eligible)])

    engagements = []
    # State distribution: queued(3), approved(2), sent(3), awaiting_reply(1), done(1)
    states = (
        ["queued"] * 3
        + ["approved"] * 2
        + ["sent"] * 3
        + ["awaiting_reply"] * 1
        + ["done"] * 1
    )
    # Action types: 5 dm, 4 comment, 1 ignore
    actions = ["dm"] * 5 + ["comment"] * 4 + ["ignore"] * 1
    random.shuffle(actions)

    for i, (sig, state, action) in enumerate(zip(eligible[:10], states, actions)):
        eid = uuid.uuid4()
        now = datetime.now(timezone.utc)
        msg = ENGAGEMENT_MESSAGES[i % len(ENGAGEMENT_MESSAGES)]

        approved_at = None
        approved_by = None
        sent_at = None
        reply_received = False
        reply_at = None
        delivery_status = None

        if state in ("approved", "sent", "awaiting_reply", "done"):
            approved_at = now - timedelta(hours=random.randint(2, 48))
            approved_by = user_id
        if state in ("sent", "awaiting_reply", "done"):
            sent_at = (
                approved_at + timedelta(minutes=random.randint(5, 60))
                if approved_at
                else None
            )
            delivery_status = "delivered"
        if state == "awaiting_reply":
            delivery_status = "delivered"
        if state == "done":
            reply_received = True
            reply_at = (
                sent_at + timedelta(hours=random.randint(1, 72)) if sent_at else None
            )

        engagements.append(
            {
                "engagement_id": eid,
                "signal_id": sig["signal_id"],
                "org_id": org_id,
                "assigned_to": user_id,
                "action_type": action,
                "state": state,
                "content_generated": msg,
                "content_final": (
                    msg if state in ("sent", "awaiting_reply", "done") else None
                ),
                "approved_by": approved_by,
                "approved_at": approved_at,
                "sent_at": sent_at,
                "delivery_status": delivery_status,
                "reply_received": reply_received,
                "reply_at": reply_at,
                "escalation_count": 0,
                "created_at": now - timedelta(hours=random.randint(24, 120)),
            }
        )

    return engagements


def build_revenue_outcomes(
    signals: list[dict],
    engagements: list[dict],
    org_id: uuid.UUID,
) -> list[dict]:
    """Build 5 revenue outcomes."""
    # Use executed signals / done+sent engagements
    done_engagements = [
        e for e in engagements if e["state"] in ("done", "sent", "awaiting_reply")
    ]
    now = datetime.now(timezone.utc)

    outcomes = []

    # Won deal 1
    eng = done_engagements[0] if len(done_engagements) > 0 else engagements[0]
    outcomes.append(
        {
            "outcome_id": uuid.uuid4(),
            "signal_id": eng["signal_id"],
            "engagement_id": eng["engagement_id"],
            "org_id": org_id,
            "crm_opportunity_id": f"OPP-{random.randint(10000, 99999)}",
            "crm_contact_id": f"CON-{random.randint(10000, 99999)}",
            "crm_platform": "salesforce",
            "meeting_scheduled": True,
            "meeting_at": now - timedelta(days=14),
            "opportunity_created": True,
            "opportunity_value": Decimal("52000.00"),
            "closed_status": "won",
            "close_date": date.today() - timedelta(days=3),
            "revenue_amount": Decimal("45000.00"),
            "recorded_at": now - timedelta(days=3),
        }
    )

    # Won deal 2
    eng = done_engagements[1] if len(done_engagements) > 1 else engagements[1]
    outcomes.append(
        {
            "outcome_id": uuid.uuid4(),
            "signal_id": eng["signal_id"],
            "engagement_id": eng["engagement_id"],
            "org_id": org_id,
            "crm_opportunity_id": f"OPP-{random.randint(10000, 99999)}",
            "crm_contact_id": f"CON-{random.randint(10000, 99999)}",
            "crm_platform": "hubspot",
            "meeting_scheduled": True,
            "meeting_at": now - timedelta(days=10),
            "opportunity_created": True,
            "opportunity_value": Decimal("35000.00"),
            "closed_status": "won",
            "close_date": date.today() - timedelta(days=1),
            "revenue_amount": Decimal("28000.00"),
            "recorded_at": now - timedelta(days=1),
        }
    )

    # Open deal 1
    eng = done_engagements[2] if len(done_engagements) > 2 else engagements[2]
    outcomes.append(
        {
            "outcome_id": uuid.uuid4(),
            "signal_id": eng["signal_id"],
            "engagement_id": eng["engagement_id"],
            "org_id": org_id,
            "crm_opportunity_id": f"OPP-{random.randint(10000, 99999)}",
            "crm_contact_id": f"CON-{random.randint(10000, 99999)}",
            "crm_platform": "salesforce",
            "meeting_scheduled": True,
            "meeting_at": now + timedelta(days=3),
            "opportunity_created": True,
            "opportunity_value": Decimal("62000.00"),
            "closed_status": "open",
            "close_date": None,
            "revenue_amount": None,
            "recorded_at": now - timedelta(days=5),
        }
    )

    # Open deal 2
    eng = engagements[3] if len(engagements) > 3 else engagements[0]
    outcomes.append(
        {
            "outcome_id": uuid.uuid4(),
            "signal_id": eng["signal_id"],
            "engagement_id": eng["engagement_id"],
            "org_id": org_id,
            "crm_opportunity_id": f"OPP-{random.randint(10000, 99999)}",
            "crm_contact_id": None,
            "crm_platform": "hubspot",
            "meeting_scheduled": False,
            "meeting_at": None,
            "opportunity_created": True,
            "opportunity_value": Decimal("35000.00"),
            "closed_status": "open",
            "close_date": None,
            "revenue_amount": None,
            "recorded_at": now - timedelta(days=2),
        }
    )

    # Lost deal
    eng = engagements[4] if len(engagements) > 4 else engagements[0]
    outcomes.append(
        {
            "outcome_id": uuid.uuid4(),
            "signal_id": eng["signal_id"],
            "engagement_id": eng["engagement_id"],
            "org_id": org_id,
            "crm_opportunity_id": f"OPP-{random.randint(10000, 99999)}",
            "crm_contact_id": f"CON-{random.randint(10000, 99999)}",
            "crm_platform": "salesforce",
            "meeting_scheduled": False,
            "meeting_at": None,
            "opportunity_created": True,
            "opportunity_value": Decimal("48000.00"),
            "closed_status": "lost",
            "close_date": date.today() - timedelta(days=7),
            "revenue_amount": None,
            "recorded_at": now - timedelta(days=7),
        }
    )

    return outcomes


PLAYBOOK_SEEDS = [
    {
        "id": uuid.uuid5(uuid.NAMESPACE_DNS, "foresignal-playbook-competitor-hijack"),
        "name": "Competitor Hijack",
        "description": "Respond when a prospect asks for alternatives or complains about a named competitor.",
        "trigger_type": "competitor_hijack",
        "trigger_config": {"hijack_opportunities": ["competitor_alternatives_ask", "competitor_complaint"]},
        "action_sequence": [
            {"type": "comment", "goal": "provide useful comparison criteria", "requires_citation": True},
            {"type": "wait", "hours": 18},
            {"type": "dm", "goal": "offer a short checklist", "requires_human_approval": True},
        ],
        "max_runs_per_day": 15,
    },
    {
        "id": uuid.uuid5(uuid.NAMESPACE_DNS, "foresignal-playbook-counter-signal"),
        "name": "Counter-Signal Suppression",
        "description": "Suppress outreach when the source says they bought, rejected us, or are out of ICP.",
        "trigger_type": "counter_signal",
        "trigger_config": {"counter_signal_types": ["already_purchased_us", "rejected_us", "out_of_icp"]},
        "action_sequence": [
            {"type": "do_not_contact", "reason": "counter-signal detected"},
            {"type": "crm_note", "goal": "save source receipt for rep context"},
        ],
        "max_runs_per_day": 200,
    },
    {
        "id": uuid.uuid5(uuid.NAMESPACE_DNS, "foresignal-playbook-pre-visit"),
        "name": "Pre-Visit Hot Account",
        "description": "Create a rep-ready task when a high-score prospect appears before any website visit.",
        "trigger_type": "composite",
        "trigger_config": {"pre_visit": True, "min_score": 75},
        "action_sequence": [
            {"type": "research", "goal": "summarize account context"},
            {"type": "slack_alert", "goal": "notify owner with quote and URL"},
            {"type": "crm_task", "goal": "create follow-up task"},
        ],
        "max_runs_per_day": 50,
    },
]


def _classify_for_seed(signal: dict) -> dict:
    try:
        from app.services.intelligence_service import classify_content

        return classify_content(signal["content"], signal["url"])
    except Exception:
        quote = " ".join(signal["content"].split()[:18])
        return {
            "buying_stage_v2": "problem_aware",
            "counter_signal_type": None,
            "hijack_opportunity": "none",
            "competitor_mentions": [],
            "ecosystem_mentions": [],
            "pre_visit": True,
            "receipts": {
                "items": [
                    {
                        "feature": "buying_stage_v2",
                        "contribution": "problem_aware",
                        "evidence_quote": quote,
                        "evidence_url": signal["url"],
                        "confidence": 0.62,
                    }
                ]
            },
            "suggested_citation": quote,
        }


def _load_existing_signals(session: Session, org_id: uuid.UUID) -> list[dict]:
    rows = session.execute(
        text(
            """
            SELECT signal_id, org_id, platform, content, url, author_handle, author_role,
                   company, platform_metadata, created_at, source_timestamp
            FROM signals
            WHERE org_id = :org_id
            ORDER BY created_at DESC
            LIMIT 100
            """
        ),
        {"org_id": str(org_id)},
    ).mappings()
    return [dict(row) for row in rows]


def seed_market_layer(session: Session, org_id: uuid.UUID, user_id: uuid.UUID, signals: list[dict]) -> dict:
    """Seed the market-intelligence layer idempotently.

    This function can run after a fresh seed or against an existing demo
    workspace that was created before the market layer existed.
    """
    created = {
        "prospects": 0,
        "signal_intelligence": 0,
        "playbooks": 0,
        "playbook_runs": 0,
        "reputation": 0,
        "memories": 0,
        "warm_paths": 0,
    }
    prospect_ids: dict[tuple[str, str], uuid.UUID] = {}

    for signal in signals:
        platform = signal["platform"].value if hasattr(signal["platform"], "value") else str(signal["platform"])
        handle = signal["author_handle"]
        prospect_id = uuid.uuid5(uuid.NAMESPACE_DNS, f"foresignal-prospect:{org_id}:{platform}:{handle}")
        prospect_ids[(platform, handle)] = prospect_id
        metadata = signal.get("platform_metadata") or {}
        session.execute(
            text(
                """
                INSERT INTO prospects
                    (id, org_id, author_handle, platform, display_name, company, role_title,
                     enrichment_data, last_seen_at)
                VALUES
                    (:id, :org_id, :author_handle, :platform, :display_name, :company, :role_title,
                     CAST(:enrichment_data AS jsonb), :last_seen_at)
                ON CONFLICT (id)
                DO UPDATE SET
                    company = EXCLUDED.company,
                    role_title = EXCLUDED.role_title,
                    enrichment_data = EXCLUDED.enrichment_data,
                    last_seen_at = EXCLUDED.last_seen_at
                """
            ),
            {
                "id": str(prospect_id),
                "org_id": str(org_id),
                "author_handle": handle,
                "platform": platform,
                "display_name": handle.replace("-", " ").replace("_", " ").title(),
                "company": signal.get("company"),
                "role_title": signal.get("author_role"),
                "enrichment_data": json.dumps({"source": "demo_seed", "metadata": metadata}),
                "last_seen_at": signal.get("created_at") or signal.get("source_timestamp"),
            },
        )
        created["prospects"] += 1

        intelligence = _classify_for_seed(signal)
        session.execute(
            text(
                """
                INSERT INTO signal_intelligence
                    (id, signal_id, org_id, buying_stage_v2, counter_signal_type,
                     hijack_opportunity, competitor_mentions, ecosystem_mentions, pre_visit,
                     receipts, suggested_citation, model_version)
                VALUES
                    (:id, :signal_id, :org_id, :buying_stage_v2, :counter_signal_type,
                     :hijack_opportunity, CAST(:competitor_mentions AS jsonb),
                     CAST(:ecosystem_mentions AS jsonb), :pre_visit, CAST(:receipts AS jsonb),
                     :suggested_citation, :model_version)
                ON CONFLICT (signal_id)
                DO UPDATE SET
                    buying_stage_v2 = EXCLUDED.buying_stage_v2,
                    counter_signal_type = EXCLUDED.counter_signal_type,
                    hijack_opportunity = EXCLUDED.hijack_opportunity,
                    competitor_mentions = EXCLUDED.competitor_mentions,
                    ecosystem_mentions = EXCLUDED.ecosystem_mentions,
                    pre_visit = EXCLUDED.pre_visit,
                    receipts = EXCLUDED.receipts,
                    suggested_citation = EXCLUDED.suggested_citation,
                    model_version = EXCLUDED.model_version
                """
            ),
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foresignal-intelligence:{signal['signal_id']}")),
                "signal_id": str(signal["signal_id"]),
                "org_id": str(org_id),
                "buying_stage_v2": intelligence["buying_stage_v2"],
                "counter_signal_type": intelligence.get("counter_signal_type"),
                "hijack_opportunity": intelligence["hijack_opportunity"],
                "competitor_mentions": json.dumps(intelligence.get("competitor_mentions", [])),
                "ecosystem_mentions": json.dumps(intelligence.get("ecosystem_mentions", [])),
                "pre_visit": intelligence.get("pre_visit", True),
                "receipts": json.dumps(intelligence.get("receipts") or {}),
                "suggested_citation": intelligence.get("suggested_citation"),
                "model_version": "demo-seed-v1",
            },
        )
        session.execute(
            text(
                """
                UPDATE signal_scores
                SET explainability = CAST(:explainability AS jsonb)
                WHERE signal_id = :signal_id AND org_id = :org_id
                """
            ),
            {
                "signal_id": str(signal["signal_id"]),
                "org_id": str(org_id),
                "explainability": json.dumps(
                    {
                        "summary": "Demo score includes source receipts for explainable intent.",
                        "receipts": (intelligence.get("receipts") or {}).get("items", []),
                    }
                ),
            },
        )
        created["signal_intelligence"] += 1

    for playbook in PLAYBOOK_SEEDS:
        session.execute(
            text(
                """
                INSERT INTO playbooks
                    (id, org_id, name, description, enabled, trigger_type, trigger_config,
                     action_sequence, max_runs_per_day, require_human_approval, created_by,
                     total_runs, successful_runs, meetings_booked, revenue_influenced)
                VALUES
                    (:id, :org_id, :name, :description, true, :trigger_type,
                     CAST(:trigger_config AS jsonb), CAST(:action_sequence AS jsonb),
                     :max_runs_per_day, true, :created_by, :total_runs, :successful_runs,
                     :meetings_booked, :revenue_influenced)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "id": str(playbook["id"]),
                "org_id": str(org_id),
                "name": playbook["name"],
                "description": playbook["description"],
                "trigger_type": playbook["trigger_type"],
                "trigger_config": json.dumps(playbook["trigger_config"]),
                "action_sequence": json.dumps(playbook["action_sequence"]),
                "max_runs_per_day": playbook["max_runs_per_day"],
                "created_by": str(user_id),
                "total_runs": 4,
                "successful_runs": 3,
                "meetings_booked": 1 if playbook["name"] == "Pre-Visit Hot Account" else 0,
                "revenue_influenced": 45000 if playbook["name"] == "Pre-Visit Hot Account" else 0,
            },
        )
        created["playbooks"] += 1

    for idx, playbook in enumerate(PLAYBOOK_SEEDS):
        signal = signals[idx % len(signals)] if signals else None
        session.execute(
            text(
                """
                INSERT INTO playbook_runs
                    (id, playbook_id, org_id, signal_id, state, current_step,
                     execution_log, workflow_id, completed_at)
                VALUES
                    (:id, :playbook_id, :org_id, :signal_id, 'completed', :current_step,
                     CAST(:execution_log AS jsonb), :workflow_id, :completed_at)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foresignal-run:{playbook['id']}")),
                "playbook_id": str(playbook["id"]),
                "org_id": str(org_id),
                "signal_id": str(signal["signal_id"]) if signal else None,
                "current_step": len(playbook["action_sequence"]),
                "execution_log": json.dumps(
                    [
                        {"step": i + 1, "action": step["type"], "status": "completed"}
                        for i, step in enumerate(playbook["action_sequence"])
                    ]
                ),
                "workflow_id": f"demo-{playbook['name'].lower().replace(' ', '-')}",
                "completed_at": datetime.now(timezone.utc) - timedelta(hours=idx + 1),
            },
        )
        created["playbook_runs"] += 1

    reddit_communities = sorted(
        {
            (signal.get("platform_metadata") or {}).get("subreddit")
            for signal in signals
            if str(signal.get("platform")) == "reddit" and (signal.get("platform_metadata") or {}).get("subreddit")
        }
    )[:6]
    for idx, community in enumerate(reddit_communities):
        handle = "foresignal_research"
        session.execute(
            text(
                """
                INSERT INTO reputation_capital
                    (id, org_id, platform, community, account_handle, karma, helpful_posts,
                     outreach_attempts, outreach_replies, downvote_ratio, health_score,
                     cooldown_until, last_engaged_at)
                VALUES
                    (:id, :org_id, 'reddit', :community, :account_handle, :karma,
                     :helpful_posts, :outreach_attempts, :outreach_replies, :downvote_ratio,
                     :health_score, :cooldown_until, :last_engaged_at)
                ON CONFLICT (org_id, platform, community, account_handle)
                DO UPDATE SET
                    karma = EXCLUDED.karma,
                    helpful_posts = EXCLUDED.helpful_posts,
                    outreach_attempts = EXCLUDED.outreach_attempts,
                    outreach_replies = EXCLUDED.outreach_replies,
                    downvote_ratio = EXCLUDED.downvote_ratio,
                    health_score = EXCLUDED.health_score,
                    cooldown_until = EXCLUDED.cooldown_until,
                    last_engaged_at = EXCLUDED.last_engaged_at
                """
            ),
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foresignal-reputation:{community}")),
                "org_id": str(org_id),
                "community": community,
                "account_handle": handle,
                "karma": 420 + idx * 37,
                "helpful_posts": 18 + idx,
                "outreach_attempts": 3 + idx,
                "outreach_replies": 1 + (idx % 3),
                "downvote_ratio": round(0.03 + idx * 0.01, 2),
                "health_score": 86 - idx * 6,
                "cooldown_until": None,
                "last_engaged_at": datetime.now(timezone.utc) - timedelta(hours=idx + 2),
            },
        )
        created["reputation"] += 1

    unique_prospects = list(prospect_ids.values())[:8]
    for idx, prospect_id in enumerate(unique_prospects):
        signal = signals[idx % len(signals)] if signals else None
        session.execute(
            text(
                """
                INSERT INTO prospect_memory
                    (id, org_id, prospect_id, memory_type, content, context, source_signal_id)
                VALUES
                    (:id, :org_id, :prospect_id, :memory_type, :content,
                     CAST(:context AS jsonb), :source_signal_id)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foresignal-memory:{prospect_id}")),
                "org_id": str(org_id),
                "prospect_id": str(prospect_id),
                "memory_type": random.choice(["preference", "objection", "interest", "context", "competitive", "timing"]),
                "content": random.choice(
                    [
                        "Prefers vendor-neutral comparison frameworks before taking a sales call.",
                        "Concerned about data quality and automated outreach that misses replies.",
                        "Evaluating intent-data tooling tied directly to Salesforce workflows.",
                        "Shows strong interest in Reddit and LinkedIn buying-signal automation.",
                    ]
                ),
                "context": json.dumps({"source": "demo_seed", "confidence": 0.82}),
                "source_signal_id": str(signal["signal_id"]) if signal else None,
            },
        )
        created["memories"] += 1

    for idx, prospect_id in enumerate(unique_prospects[:4]):
        session.execute(
            text(
                """
                INSERT INTO warm_paths
                    (id, org_id, prospect_id, path_nodes, path_edges, path_length, strength_score)
                VALUES
                    (:id, :org_id, :prospect_id, CAST(:path_nodes AS jsonb),
                     CAST(:path_edges AS jsonb), :path_length, :strength_score)
                ON CONFLICT (id) DO NOTHING
                """
            ),
            {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foresignal-warm-path:{prospect_id}")),
                "org_id": str(org_id),
                "prospect_id": str(prospect_id),
                "path_nodes": json.dumps(
                    [
                        {"type": "prospect", "label": "Target prospect"},
                        {"type": "community", "label": reddit_communities[idx % len(reddit_communities)] if reddit_communities else "r/SaaS"},
                        {"type": "customer", "label": "Existing customer champion"},
                    ]
                ),
                "path_edges": json.dumps(
                    [
                        {"label": "active in"},
                        {"label": "known by"},
                    ]
                ),
                "path_length": 2,
                "strength_score": round(0.91 - idx * 0.08, 2),
            },
        )
        created["warm_paths"] += 1

    return created


def main() -> None:
    print("Foresignal Demo Data Seeder")
    print("=" * 40)

    with Session(engine) as session:
        # Check if demo data already exists
        result = session.execute(
            text("SELECT id, org_id FROM users WHERE email = :email"),
            {"email": "demo@foresignal.io"},
        )
        existing_user = result.fetchone()
        if existing_user:
            print("Demo workspace already exists. Ensuring market-intelligence layer...")
            existing_user_id = existing_user[0]
            existing_org_id = existing_user[1]
            existing_signals = _load_existing_signals(session, existing_org_id)
            created = seed_market_layer(session, existing_org_id, existing_user_id, existing_signals)
            session.commit()
            print(f"  -> Market layer ensured: {created}")
            return

        # --- Organization ---
        print("[1/7] Creating demo organization...")
        session.execute(
            text(
                """
                INSERT INTO organizations (id, name, slug, plan, signal_count_month, icp_config, scoring_config, crm_config)
                VALUES (:id, :name, :slug, :plan, :signal_count_month, CAST(:icp_config AS jsonb), CAST(:scoring_config AS jsonb), CAST(:crm_config AS jsonb))
            """
            ),
            {
                "id": str(ORG_ID),
                "name": "Acme SaaS Inc.",
                "slug": "acme-saas",
                "plan": "pro",
                "signal_count_month": 318,
                "icp_config": '{"target_industries": ["B2B SaaS", "Enterprise Software", "Cloud Infrastructure", "DevTools"], '
                '"company_size_min": 50, "company_size_max": 2000, '
                '"target_roles": ["VP Sales", "Head of Revenue", "CRO", "Director of Sales Development", "VP Marketing", "Head of Growth"], '
                '"target_regions": ["North America", "Western Europe"], '
                '"revenue_range_min": 5000000, "revenue_range_max": 100000000, '
                '"tech_stack_signals": ["Salesforce", "HubSpot", "Outreach", "Salesloft", "Gong"], '
                '"negative_signals": ["enterprise only", "government", "non-profit"], '
                '"funding_stages": ["Series A", "Series B", "Series C"], '
                '"subreddits": ["SaaS", "sales", "startups", "CRM", "salesforce", "HubSpot"], '
                '"keywords": ["looking for", "evaluating", "need help with", "recommendation", "CRM", "sales tool"], '
                '"hn_keywords": ["CRM", "sales tool", "Salesforce", "HubSpot", "outreach", "looking for", "Ask HN", "alternative to"], '
                '"hn_feeds": ["ask", "new"], '
                '"github_repos": ["mautic/mautic", "twentyhq/twenty", "EspoCRM/espocrm", "Frappe/erpnext"], '
                '"github_keywords": ["alternative to", "looking for", "missing", "feature request", "integration", "switch from"]}',
                "scoring_config": '{"weights": {"icp_match": 0.25, "authority": 0.20, "intent": 0.25, "urgency": 0.15, "revenue": 0.15}, '
                '"thresholds": {"auto_queue": 75, "auto_ignore": 20, "review_band": [20, 75]}, '
                '"model_version": "v1.0.0-gpt4o"}',
                "crm_config": '{"platform": "salesforce", "connected": false}',
            },
        )
        print("  -> Organization 'Acme SaaS Inc.' created.")

        # --- User ---
        print("[2/7] Creating demo user...")
        password_hash = pwd_context.hash("demo1234")
        session.execute(
            text(
                """
                INSERT INTO users (id, org_id, email, password_hash, role, display_name, email_verified)
                VALUES (:id, :org_id, :email, :password_hash, :role, :display_name, :email_verified)
            """
            ),
            {
                "id": str(USER_ID),
                "org_id": str(ORG_ID),
                "email": "demo@foresignal.io",
                "password_hash": password_hash,
                "role": "owner",
                "display_name": "Demo User",
                "email_verified": True,
            },
        )
        print("  -> User 'demo@foresignal.io' created (password: demo1234).")

        # --- Signals ---
        print("[3/7] Creating 50 signals...")
        signals = build_signals(ORG_ID)
        for s in signals:
            session.execute(
                text(
                    """
                    INSERT INTO signals
                        (signal_id, org_id, platform, content, url, author_handle, author_role,
                         company, engagement_context, platform_metadata, source_timestamp,
                         ingestion_timestamp, dedup_hash, status, created_at)
                    VALUES
                        (:signal_id, :org_id, :platform, :content, :url, :author_handle, :author_role,
                         :company, :engagement_context, CAST(:platform_metadata AS jsonb), :source_timestamp,
                         :ingestion_timestamp, :dedup_hash, :status, :created_at)
                """
                ),
                {
                    "signal_id": str(s["signal_id"]),
                    "org_id": str(s["org_id"]),
                    "platform": s["platform"],
                    "content": s["content"],
                    "url": s["url"],
                    "author_handle": s["author_handle"],
                    "author_role": s["author_role"],
                    "company": s["company"],
                    "engagement_context": s["engagement_context"],
                    "platform_metadata": json.dumps(s["platform_metadata"]),
                    "source_timestamp": s["source_timestamp"],
                    "ingestion_timestamp": s["ingestion_timestamp"],
                    "dedup_hash": s["dedup_hash"],
                    "status": s["status"],
                    "created_at": s["created_at"],
                },
            )
        print(f"  -> {len(signals)} signals created.")

        # --- Scores ---
        print("[4/7] Creating signal scores...")
        scores = build_scores(signals, ORG_ID)
        for sc in scores:
            session.execute(
                text(
                    """
                    INSERT INTO signal_scores
                        (score_id, signal_id, org_id, icp_match_score, authority_score,
                         intent_probability, urgency_weight, revenue_potential, composite_score,
                         feature_snapshot, llm_extraction, model_version, scored_at)
                    VALUES
                        (:score_id, :signal_id, :org_id, :icp_match_score, :authority_score,
                         :intent_probability, :urgency_weight, :revenue_potential, :composite_score,
                         CAST(:feature_snapshot AS jsonb), CAST(:llm_extraction AS jsonb), :model_version, :scored_at)
                """
                ),
                {
                    "score_id": str(sc["score_id"]),
                    "signal_id": str(sc["signal_id"]),
                    "org_id": str(sc["org_id"]),
                    "icp_match_score": sc["icp_match_score"],
                    "authority_score": sc["authority_score"],
                    "intent_probability": sc["intent_probability"],
                    "urgency_weight": sc["urgency_weight"],
                    "revenue_potential": sc["revenue_potential"],
                    "composite_score": sc["composite_score"],
                    "feature_snapshot": json.dumps(sc["feature_snapshot"]),
                    "llm_extraction": json.dumps(sc["llm_extraction"]),
                    "model_version": sc["model_version"],
                    "scored_at": sc["scored_at"],
                },
            )
        print(f"  -> {len(scores)} signal scores created.")

        # --- Engagements ---
        print("[5/7] Creating engagements...")
        engagements = build_engagements(signals, ORG_ID, USER_ID)
        for e in engagements:
            session.execute(
                text(
                    """
                    INSERT INTO engagements
                        (engagement_id, signal_id, org_id, assigned_to, action_type, state,
                         content_generated, content_final, approved_by, approved_at, sent_at,
                         delivery_status, reply_received, reply_at, escalation_count, created_at)
                    VALUES
                        (:engagement_id, :signal_id, :org_id, :assigned_to, :action_type, :state,
                         :content_generated, :content_final, :approved_by, :approved_at, :sent_at,
                         :delivery_status, :reply_received, :reply_at, :escalation_count, :created_at)
                """
                ),
                {
                    "engagement_id": str(e["engagement_id"]),
                    "signal_id": str(e["signal_id"]),
                    "org_id": str(e["org_id"]),
                    "assigned_to": str(e["assigned_to"]) if e["assigned_to"] else None,
                    "action_type": e["action_type"],
                    "state": e["state"],
                    "content_generated": e["content_generated"],
                    "content_final": e["content_final"],
                    "approved_by": str(e["approved_by"]) if e["approved_by"] else None,
                    "approved_at": e["approved_at"],
                    "sent_at": e["sent_at"],
                    "delivery_status": e["delivery_status"],
                    "reply_received": e["reply_received"],
                    "reply_at": e["reply_at"],
                    "escalation_count": e["escalation_count"],
                    "created_at": e["created_at"],
                },
            )
        print(f"  -> {len(engagements)} engagements created.")

        # --- Revenue Outcomes ---
        print("[6/7] Creating revenue outcomes...")
        outcomes = build_revenue_outcomes(signals, engagements, ORG_ID)
        for o in outcomes:
            session.execute(
                text(
                    """
                    INSERT INTO revenue_outcomes
                        (outcome_id, signal_id, engagement_id, org_id, crm_opportunity_id,
                         crm_contact_id, crm_platform, meeting_scheduled, meeting_at,
                         opportunity_created, opportunity_value, closed_status, close_date,
                         revenue_amount, recorded_at)
                    VALUES
                        (:outcome_id, :signal_id, :engagement_id, :org_id, :crm_opportunity_id,
                         :crm_contact_id, :crm_platform, :meeting_scheduled, :meeting_at,
                         :opportunity_created, :opportunity_value, :closed_status, :close_date,
                         :revenue_amount, :recorded_at)
                """
                ),
                {
                    "outcome_id": str(o["outcome_id"]),
                    "signal_id": str(o["signal_id"]),
                    "engagement_id": (
                        str(o["engagement_id"]) if o["engagement_id"] else None
                    ),
                    "org_id": str(o["org_id"]),
                    "crm_opportunity_id": o["crm_opportunity_id"],
                    "crm_contact_id": o["crm_contact_id"],
                    "crm_platform": o["crm_platform"],
                    "meeting_scheduled": o["meeting_scheduled"],
                    "meeting_at": o["meeting_at"],
                    "opportunity_created": o["opportunity_created"],
                    "opportunity_value": o["opportunity_value"],
                    "closed_status": o["closed_status"],
                    "close_date": o["close_date"],
                    "revenue_amount": o["revenue_amount"],
                    "recorded_at": o["recorded_at"],
                },
            )
        print(f"  -> {len(outcomes)} revenue outcomes created.")

        print("[7/7] Creating market-intelligence layer...")
        created = seed_market_layer(session, ORG_ID, USER_ID, signals)
        print(f"  -> Market layer seeded: {created}")

        session.commit()
        print()
        print("=" * 40)
        print("Demo data seeded successfully!")
        print()
        print("Login credentials:")
        print("  Email:    demo@foresignal.io")
        print("  Password: demo1234")
        print()
        print(f"Organization: Acme SaaS Inc. (slug: acme-saas)")
        print(f"Signals: {len(signals)}")
        print(f"Scores:  {len(scores)}")
        print(f"Engagements: {len(engagements)}")
        print(f"Revenue Outcomes: {len(outcomes)}")
        print(f"Market Layer: {created}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nError seeding data: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
