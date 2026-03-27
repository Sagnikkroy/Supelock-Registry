from fastapi import APIRouter
from ..database import DB_PATH
import aiosqlite

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
        "service": "supelock-registry",
        "version": "0.1.0",
    }