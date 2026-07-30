import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    tenant: str = Field(min_length=2, max_length=63, pattern=r"^[a-z0-9-]+$")
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)
    device_id: str = Field(min_length=8, max_length=128)


class SessionResponse(BaseModel):
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    display_name: str
    email: EmailStr
    permissions: list[str]
    branch_ids: list[uuid.UUID]
    access_expires_at: datetime


class CurrentUserResponse(BaseModel):
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    display_name: str
    email: EmailStr
    permissions: list[str]
    branch_ids: list[uuid.UUID]
