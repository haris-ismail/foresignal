from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.playbook import PlaybookTriggerType
from app.models.user import User
from app.schemas.intelligence import (
    PlaybookListResponse,
    PlaybookRunListResponse,
    PlaybookRunResponse,
)
from app.services.playbook_service import (
    create_playbook,
    delete_playbook,
    list_playbook_runs,
    list_playbooks,
    simulate_playbook_run,
    update_playbook,
)

router = APIRouter(prefix="/playbooks", tags=["Playbooks"])


class PlaybookCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    trigger_type: PlaybookTriggerType
    trigger_config: dict | None = None
    action_sequence: list[dict] = Field(default_factory=list)
    max_runs_per_day: int = Field(default=50, ge=1, le=10_000)
    require_human_approval: bool = True
    enabled: bool = True


class PlaybookUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    trigger_type: PlaybookTriggerType | None = None
    trigger_config: dict | None = None
    action_sequence: list[dict] | None = None
    max_runs_per_day: int | None = Field(default=None, ge=1, le=10_000)
    require_human_approval: bool | None = None
    enabled: bool | None = None


@router.get("/", response_model=PlaybookListResponse)
async def get_playbooks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return {"items": await list_playbooks(db, current_user)}


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_pb(
    request: PlaybookCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "manager")),
) -> dict:
    return await create_playbook(
        db,
        user=current_user,
        name=request.name,
        description=request.description,
        trigger_type=request.trigger_type,
        trigger_config=request.trigger_config,
        action_sequence=request.action_sequence,
        max_runs_per_day=request.max_runs_per_day,
        require_human_approval=request.require_human_approval,
        enabled=request.enabled,
    )


@router.patch("/{playbook_id}")
async def patch_pb(
    playbook_id: UUID,
    request: PlaybookUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "manager")),
) -> dict:
    updated = await update_playbook(
        db,
        user=current_user,
        playbook_id=playbook_id,
        name=request.name,
        description=request.description,
        trigger_type=request.trigger_type,
        trigger_config=request.trigger_config,
        action_sequence=request.action_sequence,
        max_runs_per_day=request.max_runs_per_day,
        require_human_approval=request.require_human_approval,
        enabled=request.enabled,
    )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")
    return updated


@router.delete("/{playbook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pb(
    playbook_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> None:
    deleted = await delete_playbook(db, user=current_user, playbook_id=playbook_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")


@router.get("/runs", response_model=PlaybookRunListResponse)
async def get_runs(
    limit: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return {"items": await list_playbook_runs(db, current_user.org_id, limit)}


@router.post("/{playbook_id}/simulate", response_model=PlaybookRunResponse)
async def simulate_run(
    playbook_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    run = await simulate_playbook_run(db, playbook_id, current_user)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playbook not found")
    return run
