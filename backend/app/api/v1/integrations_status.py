from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.integrations.status import (
    get_integration_status_dict,
    get_public_auth_providers,
)
from app.models.user import User
from app.schemas.intelligence import (
    IntegrationStatusListResponse,
    PublicAuthProvidersResponse,
)

router = APIRouter(prefix="/integrations", tags=["Integrations"])


@router.get("/auth-providers", response_model=PublicAuthProvidersResponse)
async def public_auth_providers() -> dict:
    """Public: which SSO providers are configured. Consumed by the login page
    before the user has any token, so this route is intentionally unauthenticated.
    """
    return get_public_auth_providers()


@router.get("/status", response_model=IntegrationStatusListResponse)
async def integration_status(
    current_user: User = Depends(get_current_user),
) -> dict:
    return get_integration_status_dict()
