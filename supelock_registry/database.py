"""
Database layer — SQLite via aiosqlite.
Single table: actors (actor_id, public_key, created_at, revoked_at, metadata)
"""

import aiosqlite
import os

DB_PATH = os.environ.get("SUPELOCK_DB_PATH", "registry.db")


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS actors (
                actor_id    TEXT PRIMARY KEY,
                public_key  TEXT NOT NULL,
                created_at  TEXT NOT NULL DEFAULT (datetime('now')),
                revoked_at  TEXT,
                label       TEXT,
                owner       TEXT
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_actors_revoked
            ON actors (revoked_at)
        """)
        await db.commit()