import logging
import re
import uuid
from datetime import datetime, timezone

import httpx
import redis.asyncio as aioredis
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

_refresh_denylist: aioredis.Redis | None = None


async def _denylist() -> aioredis.Redis | None:
    """Lazy-init shared Redis client for refresh-token denylisting.

    Returns None if Redis is unreachable; rotation falls back to no-op rather
    than blocking auth.
    """
    global _refresh_denylist
    if _refresh_denylist is not None:
        return _refresh_denylist
    try:
        _refresh_denylist = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        await _refresh_denylist.ping()
        return _refresh_denylist
    except Exception as exc:
        logger.warning("Refresh-token denylist Redis unavailable: %s", exc)
        _refresh_denylist = None
        return None


def _denylist_key(jti: str) -> str:
    return f"refresh:revoked:{jti}"

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token,
)
from app.integrations.sendgrid import send_verification_email
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.auth import RegisterRequest, TokenResponse, UserResponse


def _slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    slug = slug.strip("-")
    return slug


async def register_user(
    db: AsyncSession, data: RegisterRequest, ip: str
) -> tuple[User, TokenResponse]:
    if not data.tos_accepted or not data.privacy_accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must accept the Terms of Service and Privacy Policy",
        )

    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalars().first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    base_slug = _slugify(data.company_name)
    slug = base_slug
    counter = 1
    while True:
        existing_org = await db.execute(
            select(Organization).where(Organization.slug == slug)
        )
        if existing_org.scalars().first() is None:
            break
        slug = f"{base_slug}-{counter}"
        counter += 1

    org = Organization(
        name=data.company_name,
        slug=slug,
    )
    db.add(org)
    await db.flush()

    user = User(
        org_id=org.id,
        email=data.email,
        password_hash=hash_password(data.password),
        role=UserRole.owner,
        display_name=data.display_name,
        email_verified=False,
        tos_accepted_at=datetime.now(timezone.utc),
        tos_accepted_ip=ip,
    )
    db.add(user)
    await db.flush()
    # Commit before returning so the issued token immediately resolves on the
    # next request. Without this, the get_db dependency commits *after* the
    # response is sent and a fast follow-up call (e.g. /auth/me) can race and
    # see no user → 401.
    await db.commit()
    await db.refresh(user)
    await db.refresh(org)

    verification_token = create_access_token(
        {"sub": str(user.id), "purpose": "email_verification"}
    )
    await send_verification_email(user.email, verification_token)

    tokens = _generate_tokens(user)
    return user, tokens


async def login_user(
    db: AsyncSession, email: str, password: str
) -> TokenResponse:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalars().first()

    if user is None or user.password_hash is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    await db.flush()

    return _generate_tokens(user)


async def google_oauth_callback(
    db: AsyncSession, code: str
) -> TokenResponse:
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )

    if token_response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to exchange authorization code with Google",
        )

    token_data = token_response.json()
    access_token = token_data.get("access_token")

    async with httpx.AsyncClient() as client:
        userinfo_response = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )

    if userinfo_response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to fetch user info from Google",
        )

    google_user = userinfo_response.json()
    google_sub = google_user["id"]
    email = google_user["email"]
    display_name = google_user.get("name", "")
    avatar_url = google_user.get("picture")

    result = await db.execute(select(User).where(User.google_sub == google_sub))
    user = result.scalars().first()

    if user is None:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalars().first()

        if user is not None:
            user.google_sub = google_sub
            if avatar_url and not user.avatar_url:
                user.avatar_url = avatar_url
            user.email_verified = True
            db.add(user)
            await db.flush()
        else:
            org_name = f"{display_name}'s Organization" if display_name else "My Organization"
            base_slug = _slugify(org_name)
            slug = base_slug
            counter = 1
            while True:
                existing_org = await db.execute(
                    select(Organization).where(Organization.slug == slug)
                )
                if existing_org.scalars().first() is None:
                    break
                slug = f"{base_slug}-{counter}"
                counter += 1

            org = Organization(name=org_name, slug=slug)
            db.add(org)
            await db.flush()

            user = User(
                org_id=org.id,
                email=email,
                google_sub=google_sub,
                role=UserRole.owner,
                display_name=display_name,
                avatar_url=avatar_url,
                email_verified=True,
            )
            db.add(user)
            await db.flush()

    user.last_login_at = datetime.now(timezone.utc)
    db.add(user)
    await db.flush()
    await db.refresh(user)

    return _generate_tokens(user)


async def verify_email(db: AsyncSession, token: str) -> User:
    try:
        payload = verify_token(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    if payload.get("purpose") != "email_verification":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid token purpose",
        )

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalars().first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user.email_verified = True
    db.add(user)
    await db.flush()
    await db.refresh(user)

    return user


async def refresh_tokens(
    db: AsyncSession, refresh_token_str: str
) -> TokenResponse:
    try:
        payload = verify_token(refresh_token_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    # Reject if this refresh token has already been rotated. Tokens minted
    # before we started emitting `jti` will have `jti=None`; treat those as
    # legacy-pass for backwards compat — they'll be replaced by `jti`-bearing
    # tokens on the next rotation.
    jti = payload.get("jti")
    redis_client = await _denylist()
    if jti and redis_client is not None:
        try:
            already_used = await redis_client.exists(_denylist_key(jti))
            if already_used:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Refresh token already used",
                )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Refresh denylist check failed (fail-open): %s", exc)

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalars().first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    # Mark the old jti revoked. TTL matches the refresh-token expiry so we
    # don't keep dead entries forever.
    if jti and redis_client is not None:
        try:
            ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
            await redis_client.set(_denylist_key(jti), "1", ex=ttl)
        except Exception as exc:
            logger.warning("Refresh denylist write failed: %s", exc)

    return _generate_tokens(user)


def _generate_tokens(user: User) -> TokenResponse:
    token_data = {
        "sub": str(user.id),
        "org_id": str(user.org_id),
        "role": user.role.value if hasattr(user.role, "value") else user.role,
    }
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token({"sub": str(user.id)})
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )
