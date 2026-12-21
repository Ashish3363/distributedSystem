"""/users endpoints. Reads use a replica session, writes use a primary session."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.replication import node_info
from app.db.session import get_read_session, get_write_session
from app.models import User
from app.schemas import (
    DeleteResponse,
    UserCreate,
    UserListResponse,
    UserOut,
    UserResponse,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])


# ---------- Reads: served by a replica ----------

@router.get("", response_model=UserListResponse)
def list_users(
    city: str | None = None,
    is_active: bool | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_read_session),
):
    """List users, with optional filters and paging."""
    stmt = select(User).order_by(User.id).limit(limit).offset(offset)
    if city is not None:
        stmt = stmt.where(User.city == city)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    users = session.scalars(stmt).all()
    return UserListResponse(
        data=[UserOut.model_validate(u) for u in users],
        limit=limit,
        offset=offset,
        meta=node_info(session),
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int, session: Session = Depends(get_read_session)):
    """Get one user by id."""
    user = session.get(User, user_id)
    if user is None:
        # Could also be replication lag if the user was created a moment ago.
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(data=UserOut.model_validate(user), meta=node_info(session))


# ---------- Writes: served by the primary ----------

@router.post("", response_model=UserResponse, status_code=201)
def create_user(payload: UserCreate, session: Session = Depends(get_write_session)):
    """Create a user. Returns 409 if the email is taken."""
    user = User(**payload.model_dump())
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Email already exists")
    return UserResponse(data=UserOut.model_validate(user), meta=node_info(session))


@router.put("/{user_id}", response_model=UserResponse)
def update_user(user_id: int, payload: UserUpdate, session: Session = Depends(get_write_session)):
    """Update only the fields sent in the body."""
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    changes = payload.model_dump(exclude_unset=True)
    # These columns are NOT NULL, so an explicit null is rejected.
    for field in ("name", "email", "is_active"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"'{field}' cannot be null")
    for field, value in changes.items():
        setattr(user, field, value)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Email already exists")
    return UserResponse(data=UserOut.model_validate(user), meta=node_info(session))


@router.delete("/{user_id}", response_model=DeleteResponse)
def delete_user(user_id: int, session: Session = Depends(get_write_session)):
    """Delete a user by id."""
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    session.delete(user)
    session.commit()
    return DeleteResponse(deleted_id=user_id, meta=node_info(session))
