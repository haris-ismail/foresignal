import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrgResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    plan: str
    signal_count_month: int
    icp_config: dict | None
    scoring_config: dict | None
    created_at: datetime


class OrgUpdateRequest(BaseModel):
    name: str | None = None
    icp_config: dict | None = None
    scoring_config: dict | None = None


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str | None
    avatar_url: str | None
    role: str
    email_verified: bool
    last_login_at: datetime | None
    created_at: datetime


class InviteRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="sdr")


class RoleUpdateRequest(BaseModel):
    role: str


class InviteAcceptRequest(BaseModel):
    token: str
    display_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
