"""Request and response models for /users."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.meta import NodeMeta


class UserCreate(BaseModel):
    """Body for POST /users."""

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=255)
    age: int | None = Field(default=None, ge=0)
    city: str | None = Field(default=None, max_length=100)
    is_active: bool = True


class UserUpdate(BaseModel):
    """Body for PUT /users/{id}. Send only the fields to change."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = Field(default=None, max_length=255)
    age: int | None = Field(default=None, ge=0)
    city: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class UserOut(BaseModel):
    """A user as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    age: int | None
    city: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserResponse(BaseModel):
    """One user plus the node that served it."""

    data: UserOut
    meta: NodeMeta


class UserListResponse(BaseModel):
    """A page of users plus the node that served it."""

    data: list[UserOut]
    limit: int
    offset: int
    meta: NodeMeta


class DeleteResponse(BaseModel):
    """Result of DELETE /users/{id}."""

    deleted_id: int
    meta: NodeMeta
