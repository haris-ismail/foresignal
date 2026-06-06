from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.intelligence import (
    MemoryCreateRequest,
    MemoryCreatedResponse,
    NetworkOverviewResponse,
    ProspectMemoryResponse,
)
from app.services.network_service import add_local_memory, get_network_overview, get_prospect_memory

router = APIRouter(prefix="/network", tags=["Network"])


@router.get("/overview", response_model=NetworkOverviewResponse)
async def network_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return await get_network_overview(db, current_user.org_id)


@router.get("/prospects/{prospect_id}/memory", response_model=ProspectMemoryResponse)
async def prospect_memory(
    prospect_id: UUID,
    q: str | None = Query(default=None, description="Free-text memory search query passed to Mem0"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return await get_prospect_memory(db, current_user.org_id, prospect_id, query=q)


@router.post("/prospects/{prospect_id}/memory", response_model=MemoryCreatedResponse)
async def create_memory(
    prospect_id: UUID,
    payload: MemoryCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    item = await add_local_memory(
        db,
        org_id=current_user.org_id,
        prospect_id=prospect_id,
        memory_type=payload.memory_type,
        content=payload.content,
        context=payload.context,
    )
    return {
        "id": str(item.id),
        "prospect_id": str(item.prospect_id),
        "memory_type": item.memory_type.value,
        "content": item.content,
        "context": item.context,
        "mem0_id": item.mem0_id,
        "created_at": item.created_at.isoformat(),
    }
