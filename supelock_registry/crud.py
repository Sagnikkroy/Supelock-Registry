"""
Database operations for actors.
All queries go through here — routes stay thin.
"""

from typing import Optional
import aiosqlite
from .database import get_db


async def create_actor(
    actor_id: str,
    public_key: str,
    label: Optional[str],
    owner: Optional[str],
) -> dict:
    db = await get_db()
    try:
        await db.execute(
            """
            INSERT INTO actors (actor_id, public_key, label, owner)
            VALUES (?, ?, ?, ?)
            """,
            (actor_id, public_key, label, owner),
        )
        await db.commit()
        row = await _fetch_actor(db, actor_id)
        return dict(row)
    finally:
        await db.close()


async def get_actor(actor_id: str) -> Optional[dict]:
    db = await get_db()
    try:
        row = await _fetch_actor(db, actor_id)
        return dict(row) if row else None
    finally:
        await db.close()


async def revoke_actor(actor_id: str) -> Optional[dict]:
    db = await get_db()
    try:
        await db.execute(
            "UPDATE actors SET revoked_at = datetime('now') WHERE actor_id = ? AND revoked_at IS NULL",
            (actor_id,),
        )
        await db.commit()
        row = await _fetch_actor(db, actor_id)
        return dict(row) if row else None
    finally:
        await db.close()


async def list_actors(owner: Optional[str] = None, include_revoked: bool = False) -> list[dict]:
    db = await get_db()
    try:
        conditions = []
        params = []
        if owner:
            conditions.append("owner = ?")
            params.append(owner)
        if not include_revoked:
            conditions.append("revoked_at IS NULL")
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        cursor = await db.execute(
            f"SELECT * FROM actors {where} ORDER BY created_at DESC",
            params,
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def actor_exists(actor_id: str) -> bool:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT 1 FROM actors WHERE actor_id = ?", (actor_id,)
        )
        return await cursor.fetchone() is not None
    finally:
        await db.close()


async def _fetch_actor(db: aiosqlite.Connection, actor_id: str):
    cursor = await db.execute(
        "SELECT * FROM actors WHERE actor_id = ?", (actor_id,)
    )
    return await cursor.fetchone()