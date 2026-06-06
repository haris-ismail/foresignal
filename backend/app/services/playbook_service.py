from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.playbook import Playbook, PlaybookRun, PlaybookRunState, PlaybookTriggerType
from app.models.user import User


DEFAULT_PLAYBOOKS = [
    {
        "name": "Competitor Hijack",
        "description": "Respond when a prospect asks for alternatives or complains about a named competitor.",
        "trigger_type": PlaybookTriggerType.competitor_hijack,
        "trigger_config": {"hijack_opportunities": ["competitor_alternatives_ask", "competitor_complaint"]},
        "action_sequence": [
            {"type": "comment", "goal": "provide useful comparison criteria", "requires_citation": True},
            {"type": "wait", "hours": 18},
            {"type": "dm", "goal": "offer a short checklist, not a demo pitch", "requires_human_approval": True},
        ],
        "max_runs_per_day": 15,
    },
    {
        "name": "Counter-Signal Suppression",
        "description": "Suppress outreach when the thread says they already bought, rejected us, or are out of ICP.",
        "trigger_type": PlaybookTriggerType.counter_signal,
        "trigger_config": {"counter_signal_types": ["already_purchased_us", "rejected_us", "out_of_icp"]},
        "action_sequence": [
            {"type": "do_not_contact", "reason": "counter-signal detected"},
            {"type": "crm_note", "goal": "save the source receipt for rep context"},
        ],
        "max_runs_per_day": 200,
    },
    {
        "name": "Pre-Visit Hot Account",
        "description": "Create a rep-ready task when a high-score prospect appears before any website visit.",
        "trigger_type": PlaybookTriggerType.composite,
        "trigger_config": {"pre_visit": True, "min_score": 75},
        "action_sequence": [
            {"type": "research", "goal": "summarize account context"},
            {"type": "slack_alert", "goal": "notify owner with quote and URL"},
            {"type": "crm_task", "goal": "create follow-up task"},
        ],
        "max_runs_per_day": 50,
    },
]


async def ensure_default_playbooks(db: AsyncSession, user: User) -> None:
    result = await db.execute(select(Playbook.id).where(Playbook.org_id == user.org_id).limit(1))
    if result.scalar_one_or_none():
        return
    for item in DEFAULT_PLAYBOOKS:
        db.add(
            Playbook(
                org_id=user.org_id,
                name=item["name"],
                description=item["description"],
                trigger_type=item["trigger_type"],
                trigger_config=item["trigger_config"],
                action_sequence=item["action_sequence"],
                max_runs_per_day=item["max_runs_per_day"],
                require_human_approval=True,
                created_by=user.id,
            )
        )
    await db.flush()


async def list_playbooks(db: AsyncSession, user: User) -> list[dict]:
    await ensure_default_playbooks(db, user)
    result = await db.execute(
        select(Playbook).where(Playbook.org_id == user.org_id).order_by(Playbook.name)
    )
    return [_playbook_dict(pb) for pb in result.scalars().all()]


async def list_playbook_runs(db: AsyncSession, org_id: UUID, limit: int = 25) -> list[dict]:
    result = await db.execute(
        select(PlaybookRun)
        .where(PlaybookRun.org_id == org_id)
        .order_by(desc(PlaybookRun.started_at))
        .limit(limit)
    )
    return [_run_dict(run) for run in result.scalars().all()]


async def create_playbook(
    db: AsyncSession,
    *,
    user: User,
    name: str,
    description: str | None,
    trigger_type: PlaybookTriggerType,
    trigger_config: dict | None,
    action_sequence: list[dict],
    max_runs_per_day: int = 50,
    require_human_approval: bool = True,
    enabled: bool = True,
) -> dict:
    playbook = Playbook(
        org_id=user.org_id,
        name=name,
        description=description,
        trigger_type=trigger_type,
        trigger_config=trigger_config or {},
        action_sequence=action_sequence,
        max_runs_per_day=max_runs_per_day,
        require_human_approval=require_human_approval,
        enabled=enabled,
        created_by=user.id,
    )
    db.add(playbook)
    await db.flush()
    await db.refresh(playbook)
    return _playbook_dict(playbook)


async def update_playbook(
    db: AsyncSession,
    *,
    user: User,
    playbook_id: UUID,
    name: str | None = None,
    description: str | None = None,
    trigger_type: PlaybookTriggerType | None = None,
    trigger_config: dict | None = None,
    action_sequence: list[dict] | None = None,
    max_runs_per_day: int | None = None,
    require_human_approval: bool | None = None,
    enabled: bool | None = None,
) -> dict | None:
    result = await db.execute(
        select(Playbook).where(Playbook.id == playbook_id, Playbook.org_id == user.org_id)
    )
    playbook = result.scalars().first()
    if playbook is None:
        return None

    if name is not None:
        playbook.name = name
    if description is not None:
        playbook.description = description
    if trigger_type is not None:
        playbook.trigger_type = trigger_type
    if trigger_config is not None:
        playbook.trigger_config = trigger_config
    if action_sequence is not None:
        playbook.action_sequence = action_sequence
    if max_runs_per_day is not None:
        playbook.max_runs_per_day = max_runs_per_day
    if require_human_approval is not None:
        playbook.require_human_approval = require_human_approval
    if enabled is not None:
        playbook.enabled = enabled

    await db.flush()
    await db.refresh(playbook)
    return _playbook_dict(playbook)


async def delete_playbook(
    db: AsyncSession,
    *,
    user: User,
    playbook_id: UUID,
) -> bool:
    result = await db.execute(
        select(Playbook).where(Playbook.id == playbook_id, Playbook.org_id == user.org_id)
    )
    playbook = result.scalars().first()
    if playbook is None:
        return False
    await db.delete(playbook)
    await db.flush()
    return True


async def simulate_playbook_run(db: AsyncSession, playbook_id: UUID, user: User) -> dict | None:
    result = await db.execute(
        select(Playbook).where(Playbook.id == playbook_id, Playbook.org_id == user.org_id)
    )
    playbook = result.scalars().first()
    if not playbook:
        return None
    run = PlaybookRun(
        playbook_id=playbook.id,
        org_id=user.org_id,
        state=PlaybookRunState.completed,
        current_step=len(playbook.action_sequence),
        completed_at=datetime.now(timezone.utc),
        execution_log=[
            {"step": idx + 1, "action": step.get("type"), "status": "simulated"}
            for idx, step in enumerate(playbook.action_sequence)
        ],
    )
    playbook.total_runs += 1
    playbook.successful_runs += 1
    db.add(run)
    await db.flush()
    return _run_dict(run)


def _playbook_dict(playbook: Playbook) -> dict:
    return {
        "id": str(playbook.id),
        "name": playbook.name,
        "description": playbook.description,
        "enabled": playbook.enabled,
        "trigger_type": playbook.trigger_type.value,
        "trigger_config": playbook.trigger_config,
        "action_sequence": playbook.action_sequence,
        "max_runs_per_day": playbook.max_runs_per_day,
        "require_human_approval": playbook.require_human_approval,
        "stats": {
            "total_runs": playbook.total_runs,
            "successful_runs": playbook.successful_runs,
            "meetings_booked": playbook.meetings_booked,
            "revenue_influenced": playbook.revenue_influenced,
        },
    }


def _run_dict(run: PlaybookRun) -> dict:
    return {
        "id": str(run.id),
        "playbook_id": str(run.playbook_id),
        "signal_id": str(run.signal_id) if run.signal_id else None,
        "state": run.state.value,
        "current_step": run.current_step,
        "execution_log": run.execution_log,
        "workflow_id": run.workflow_id,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }
