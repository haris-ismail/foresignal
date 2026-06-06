from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.integrations.status import get_integration_status_dict
from app.models.signal import Signal
from app.models.signal_intelligence import (
    BuyingStage,
    CounterSignalType,
    HijackOpportunity,
    SignalIntelligence,
)
from app.models.signal_score import SignalScore

COMPETITOR_TERMS = {
    "common room",
    "clay",
    "apollo",
    "warmly",
    "6sense",
    "usergems",
    "amplemarket",
    "11x",
    "artisan",
    "gong",
    "clari",
}


def classify_content(content: str, url: str = "") -> dict:
    """Deterministic fallback classifier used when the LLM has not populated v2 fields."""
    lower = content.lower()
    competitor_mentions = sorted([term for term in COMPETITOR_TERMS if term in lower])

    if any(term in lower for term in ["already bought", "we chose", "signed with", "implemented"]):
        counter = CounterSignalType.already_purchased_competitor.value
    elif any(term in lower for term in ["churned", "cancelled", "moved off", "left "]):
        counter = CounterSignalType.churned_from_competitor.value
    elif any(term in lower for term in ["not interested", "stop emailing", "spammy"]):
        counter = CounterSignalType.burned_by_outreach.value
    else:
        counter = None

    if any(term in lower for term in ["poc", "pilot", "trial", "shortlist"]):
        stage = BuyingStage.in_poc.value
    elif any(term in lower for term in ["compare", "versus", "vs ", "alternative", "recommend"]):
        stage = BuyingStage.vendor_evaluating.value
    elif any(term in lower for term in ["looking for", "need a tool", "budget", "evaluating"]):
        stage = BuyingStage.solution_aware.value
    elif any(term in lower for term in ["struggling", "pain", "manual", "broken", "frustrated"]):
        stage = BuyingStage.problem_aware.value
    elif counter:
        stage = BuyingStage.post_purchase.value
    else:
        stage = BuyingStage.none.value

    if competitor_mentions and any(term in lower for term in ["alternative", "replace", "switch"]):
        hijack = HijackOpportunity.competitor_alternatives_ask.value
    elif competitor_mentions and any(term in lower for term in ["hate", "expensive", "missing", "slow"]):
        hijack = HijackOpportunity.competitor_complaint.value
    elif competitor_mentions:
        hijack = HijackOpportunity.stack_replacement.value
    else:
        hijack = HijackOpportunity.none.value

    quote = _best_quote(content)
    receipts = {
        "items": [
            {
                "feature": "buying_stage_v2",
                "contribution": stage,
                "evidence_quote": quote,
                "evidence_url": url,
                "confidence": 0.72 if stage != BuyingStage.none.value else 0.35,
            }
        ]
    }
    if counter:
        receipts["items"].append(
            {
                "feature": "counter_signal_type",
                "contribution": counter,
                "evidence_quote": quote,
                "evidence_url": url,
                "confidence": 0.78,
            }
        )

    return {
        "buying_stage_v2": stage,
        "counter_signal_type": counter,
        "hijack_opportunity": hijack,
        "competitor_mentions": competitor_mentions,
        "ecosystem_mentions": [],
        "pre_visit": True,
        "receipts": receipts,
        "suggested_citation": quote,
    }


def _best_quote(content: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", content.strip())
    ranked = sorted(sentences, key=lambda s: len(s), reverse=True)
    quote = (ranked[0] if ranked else content).strip()
    return quote[:300]


async def ensure_signal_intelligence(db: AsyncSession, signal: Signal) -> SignalIntelligence:
    existing = await db.execute(
        select(SignalIntelligence).where(SignalIntelligence.signal_id == signal.signal_id)
    )
    record = existing.scalars().first()
    if record:
        return record

    classified = classify_content(signal.content, signal.url)
    record = SignalIntelligence(
        signal_id=signal.signal_id,
        org_id=signal.org_id,
        buying_stage_v2=classified["buying_stage_v2"],
        counter_signal_type=classified["counter_signal_type"],
        hijack_opportunity=classified["hijack_opportunity"],
        competitor_mentions=classified["competitor_mentions"],
        ecosystem_mentions=classified["ecosystem_mentions"],
        pre_visit=classified["pre_visit"],
        receipts=classified["receipts"],
        suggested_citation=classified["suggested_citation"],
        model_version="heuristic-v1",
    )
    db.add(record)
    await db.flush()
    return record


async def get_market_overview(db: AsyncSession, org_id: UUID) -> dict:
    rows = await db.execute(
        select(Signal)
        .options(selectinload(Signal.score), selectinload(Signal.intelligence))
        .where(Signal.org_id == org_id)
        .order_by(desc(Signal.created_at))
        .limit(100)
    )
    signals = rows.scalars().all()
    for signal in signals:
        if signal.intelligence is None:
            await ensure_signal_intelligence(db, signal)

    rows = await db.execute(
        select(Signal)
        .options(selectinload(Signal.score), selectinload(Signal.intelligence))
        .where(Signal.org_id == org_id)
        .order_by(desc(Signal.created_at))
        .limit(100)
    )
    signals = rows.scalars().all()

    stage_counts = Counter(
        (s.intelligence.buying_stage_v2.value if s.intelligence else "none")
        for s in signals
    )
    competitor_counts = Counter()
    for signal in signals:
        if signal.intelligence and signal.intelligence.competitor_mentions:
            competitor_counts.update(signal.intelligence.competitor_mentions)

    pre_visit_signals = [
        _signal_card(s)
        for s in signals
        if s.intelligence and s.intelligence.pre_visit
    ][:8]
    counter_signals = [
        _signal_card(s)
        for s in signals
        if s.intelligence and s.intelligence.counter_signal_type
    ][:8]
    hijack_signals = [
        _signal_card(s)
        for s in signals
        if s.intelligence and s.intelligence.hijack_opportunity.value != "none"
    ][:8]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "signals_analyzed": len(signals),
            "pre_visit_count": len(pre_visit_signals),
            "counter_signal_count": len(counter_signals),
            "hijack_opportunity_count": len(hijack_signals),
            "configured_integrations": get_integration_status_dict()["summary"]["configured_count"],
        },
        "buying_stage_breakdown": [
            {"stage": stage, "count": count}
            for stage, count in stage_counts.most_common()
        ],
        "competitor_mentions": [
            {"name": name, "count": count}
            for name, count in competitor_counts.most_common(8)
        ],
        "pre_visit_feed": pre_visit_signals,
        "counter_signals": counter_signals,
        "hijack_opportunities": hijack_signals,
    }


async def list_signal_receipts(db: AsyncSession, org_id: UUID, limit: int = 20) -> list[dict]:
    result = await db.execute(
        select(Signal)
        .options(selectinload(Signal.score), selectinload(Signal.intelligence))
        .where(Signal.org_id == org_id)
        .order_by(desc(Signal.created_at))
        .limit(limit)
    )
    signals = result.scalars().all()
    for signal in signals:
        if signal.intelligence is None:
            await ensure_signal_intelligence(db, signal)
    return [_signal_card(signal) for signal in signals]


async def get_score_heatmap(db: AsyncSession, org_id: UUID) -> list[dict]:
    result = await db.execute(
        select(
            Signal.platform,
            func.coalesce(SignalScore.composite_score, 0).label("score"),
            func.count(Signal.signal_id).label("count"),
        )
        .outerjoin(SignalScore, SignalScore.signal_id == Signal.signal_id)
        .where(Signal.org_id == org_id)
        .group_by(Signal.platform, "score")
        .order_by(Signal.platform)
    )
    buckets: dict[str, dict[str, int]] = {}
    for platform, score, count in result.all():
        score_value = float(score or 0)
        bucket = "hot" if score_value >= 80 else "warm" if score_value >= 50 else "cool"
        platform_key = platform.value if hasattr(platform, "value") else str(platform)
        buckets.setdefault(platform_key, {"hot": 0, "warm": 0, "cool": 0})
        buckets[platform_key][bucket] += count
    return [{"platform": key, **value} for key, value in buckets.items()]


def _signal_card(signal: Signal) -> dict:
    score = signal.score.composite_score if signal.score else None
    intelligence = signal.intelligence
    return {
        "signal_id": str(signal.signal_id),
        "platform": signal.platform.value if hasattr(signal.platform, "value") else str(signal.platform),
        "author_handle": signal.author_handle,
        "company": signal.company,
        "content": signal.content[:360],
        "url": signal.url,
        "score": score,
        "buying_stage_v2": intelligence.buying_stage_v2.value if intelligence else "none",
        "counter_signal_type": intelligence.counter_signal_type.value if intelligence and intelligence.counter_signal_type else None,
        "hijack_opportunity": intelligence.hijack_opportunity.value if intelligence else "none",
        "competitor_mentions": intelligence.competitor_mentions if intelligence else [],
        "receipts": intelligence.receipts if intelligence else None,
        "suggested_citation": intelligence.suggested_citation if intelligence else None,
    }
