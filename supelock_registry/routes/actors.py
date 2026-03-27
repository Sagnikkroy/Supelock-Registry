"""
Actor routes — the core registry API.

POST   /actors/register        Register a new actor
GET    /actors/{actor_id}      Look up an actor's public key
DELETE /actors/{actor_id}      Revoke an actor
GET    /actors                 List actors (filter by owner)
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from ..schemas import (
    RegisterRequest,
    RegisterResponse,
    ActorResponse,
    RevokeResponse,
    ErrorResponse,
)
from .. import crud

router = APIRouter(tags=["actors"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=201,
    responses={409: {"model": ErrorResponse}},
)
async def register_actor(body: RegisterRequest):
    """
    Register a new actor with its Ed25519 public key.

    The actor_id must be unique. If already registered, returns 409.
    The SDK calls this automatically on first use.
    """
    if await crud.actor_exists(body.actor_id):
        raise HTTPException(
            status_code=409,
            detail=f"Actor '{body.actor_id}' is already registered. Use a different actor_id or revoke the existing one first.",
        )

    row = await crud.create_actor(
        actor_id=body.actor_id,
        public_key=body.public_key,
        label=body.label,
        owner=body.owner,
    )

    return RegisterResponse(
        actor_id=row["actor_id"],
        public_key=row["public_key"],
        created_at=row["created_at"],
        message=f"Actor '{body.actor_id}' registered successfully.",
    )


@router.get(
    "/{actor_id}",
    response_model=ActorResponse,
    responses={404: {"model": ErrorResponse}, 410: {"model": ErrorResponse}},
)
async def get_actor(actor_id: str):
    """
    Look up an actor's public key by actor_id.

    The middleware calls this on every incoming Supelock request
    to fetch the key needed to verify the signature.

    Returns 410 Gone if the actor exists but has been revoked.
    """
    row = await crud.get_actor(actor_id)

    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"Actor '{actor_id}' not found.",
        )

    if row["revoked_at"] is not None:
        raise HTTPException(
            status_code=410,
            detail=f"Actor '{actor_id}' has been revoked.",
        )

    return ActorResponse(
        actor_id=row["actor_id"],
        public_key=row["public_key"],
        created_at=row["created_at"],
        revoked=False,
        label=row["label"],
        owner=row["owner"],
    )


@router.delete(
    "/{actor_id}",
    response_model=RevokeResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def revoke_actor(actor_id: str):
    """
    Revoke an actor. Revoked actors fail middleware verification immediately.

    This is a soft delete — the actor record is preserved for audit purposes,
    only revoked_at is set. The actor cannot re-register with the same actor_id.
    """
    row = await crud.get_actor(actor_id)

    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"Actor '{actor_id}' not found.",
        )

    if row["revoked_at"] is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Actor '{actor_id}' is already revoked.",
        )

    updated = await crud.revoke_actor(actor_id)

    return RevokeResponse(
        actor_id=actor_id,
        revoked=True,
        message=f"Actor '{actor_id}' has been revoked. All future requests will be rejected.",
    )


@router.get(
    "",
    response_model=list[ActorResponse],
)
async def list_actors(
    owner: Optional[str] = Query(default=None, description="Filter by owner"),
    include_revoked: bool = Query(default=False, description="Include revoked actors"),
):
    """
    List registered actors. Useful for dashboards and auditing.
    """
    rows = await crud.list_actors(owner=owner, include_revoked=include_revoked)
    return [
        ActorResponse(
            actor_id=r["actor_id"],
            public_key=r["public_key"],
            created_at=r["created_at"],
            revoked=r["revoked_at"] is not None,
            label=r["label"],
            owner=r["owner"],
        )
        for r in rows
    ]