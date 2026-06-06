import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from jose import jwt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.dependencies import get_current_user, get_db, require_role
from app.core.security import ALGORITHM, hash_password, verify_token
from app.integrations.sendgrid import send_invite_email
from app.models.user import User, UserRole
from app.schemas.auth import TokenResponse
from app.schemas.organization import (
    InviteAcceptRequest,
    InviteRequest,
    MemberResponse,
    OrgResponse,
    OrgUpdateRequest,
    RoleUpdateRequest,
)

router = APIRouter(prefix="/org", tags=["Organization & Team"])

ADMIN_ROLES = ("owner", "admin")


# ── GET / ── get current org ─────────────────────────────────
@router.get("/", response_model=OrgResponse)
async def get_current_org(
    current_user: User = Depends(get_current_user),
) -> OrgResponse:
    org = current_user.organization
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )
    return OrgResponse.model_validate(org)


# ── PATCH / ── update org ────────────────────────────────────
@router.patch("/", response_model=OrgResponse)
async def update_org(
    data: OrgUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> OrgResponse:
    org = current_user.organization
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    if data.name is not None:
        org.name = data.name
    # Merge (don't overwrite) the JSONB configs. The Settings UI only sends the
    # keys it knows about, so a full replace would wipe ingestion-only keys like
    # hn_keywords / github_repos. Reassigning a NEW dict marks the column dirty.
    if data.icp_config is not None:
        org.icp_config = {**(org.icp_config or {}), **data.icp_config}
    if data.scoring_config is not None:
        org.scoring_config = {**(org.scoring_config or {}), **data.scoring_config}

    db.add(org)
    await db.flush()
    await db.refresh(org)
    return OrgResponse.model_validate(org)


# ── GET /members ── list all org members ─────────────────────
@router.get("/members", response_model=list[MemberResponse])
async def list_members(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MemberResponse]:
    result = await db.execute(
        select(User)
        .where(User.org_id == current_user.org_id)
        .order_by(User.created_at.asc())
    )
    users = result.scalars().all()
    return [MemberResponse.model_validate(u) for u in users]


# ── POST /invite ── send invite email ────────────────────────
@router.post("/invite", status_code=201)
async def invite_member(
    data: InviteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> dict:
    # Validate requested role
    valid_roles = {r.value for r in UserRole}
    if data.role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{data.role}'. Valid roles: {', '.join(sorted(valid_roles))}",
        )

    # Check if email already exists in org
    existing = await db.execute(
        select(User).where(User.email == data.email, User.org_id == current_user.org_id)
    )
    if existing.scalars().first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email is already a member of this organization",
        )

    # Generate invite token (JWT with email + org_id + role, 48h expiry)
    expire = datetime.now(timezone.utc) + timedelta(hours=48)
    invite_payload = {
        "email": data.email,
        "org_id": str(current_user.org_id),
        "role": data.role,
        "type": "invite",
        "exp": expire,
    }
    invite_token = jwt.encode(invite_payload, settings.SECRET_KEY, algorithm=ALGORITHM)

    # Send invite email
    inviter_name = current_user.display_name or current_user.email
    org_name = current_user.organization.name if current_user.organization else "your organization"
    await send_invite_email(data.email, inviter_name, org_name, invite_token)

    return {"detail": f"Invitation sent to {data.email}"}


# ── PATCH /members/{user_id}/role ── change member role ──────
@router.patch("/members/{user_id}/role", response_model=MemberResponse)
async def change_member_role(
    user_id: uuid.UUID,
    data: RoleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> MemberResponse:
    # Validate requested role
    valid_roles = {r.value for r in UserRole}
    if data.role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{data.role}'. Valid roles: {', '.join(sorted(valid_roles))}",
        )

    # Cannot change own role
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role",
        )

    # Find the target user in same org
    result = await db.execute(
        select(User).where(User.id == user_id, User.org_id == current_user.org_id)
    )
    target_user = result.scalars().first()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organization",
        )

    # Cannot demote last owner
    if target_user.role == UserRole.owner and data.role != "owner":
        owner_count_result = await db.execute(
            select(func.count())
            .select_from(User)
            .where(User.org_id == current_user.org_id, User.role == UserRole.owner)
        )
        owner_count = owner_count_result.scalar_one()
        if owner_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the last owner of the organization",
            )

    target_user.role = UserRole(data.role)
    db.add(target_user)
    await db.flush()
    await db.refresh(target_user)
    return MemberResponse.model_validate(target_user)


# ── DELETE /members/{user_id} ── remove member ───────────────
@router.delete("/members/{user_id}", status_code=204)
async def remove_member(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> None:
    # Cannot remove self
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove yourself from the organization",
        )

    # Find the target user in same org
    result = await db.execute(
        select(User).where(User.id == user_id, User.org_id == current_user.org_id)
    )
    target_user = result.scalars().first()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organization",
        )

    # Cannot remove last owner
    if target_user.role == UserRole.owner:
        owner_count_result = await db.execute(
            select(func.count())
            .select_from(User)
            .where(User.org_id == current_user.org_id, User.role == UserRole.owner)
        )
        owner_count = owner_count_result.scalar_one()
        if owner_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the last owner of the organization",
            )

    await db.delete(target_user)
    await db.flush()


# ── POST /accept-invite/{token} ── accept invite ─────────────
@router.post("/accept-invite/{token}", response_model=TokenResponse)
async def accept_invite(
    token: str,
    data: InviteAcceptRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    # Decode the invite token
    try:
        payload = verify_token(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invite token",
        )

    if payload.get("type") != "invite":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid token type",
        )

    email = payload.get("email")
    org_id_str = payload.get("org_id")
    role = payload.get("role", "sdr")

    if not email or not org_id_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed invite token",
        )

    org_id = uuid.UUID(org_id_str)

    # Check if user already exists
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalars().first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    # Create the new user
    user = User(
        org_id=org_id,
        email=email,
        password_hash=hash_password(data.password),
        role=UserRole(role),
        display_name=data.display_name,
        email_verified=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    # Generate tokens
    from app.core.security import create_access_token, create_refresh_token

    token_data = {
        "sub": str(user.id),
        "org_id": str(user.org_id),
        "role": user.role.value,
    }
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )
