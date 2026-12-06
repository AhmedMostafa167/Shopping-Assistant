"""Health checks for Docker, load balancers and orchestrators.

/health answers whenever the process runs. /health/ready also checks the database, the one
dependency the API cannot serve without. The model providers are deliberately not checked: an
outage at Groq or Cohere should not take the API out of rotation, and every check would cost a
rate-limited call.
"""
import asyncio

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from helpers.config import Settings, get_settings
from helpers.logging import get_logger

logger = get_logger(__name__)

# Long enough for a busy database, short enough that a hung one fails the probe.
DATABASE_CHECK_TIMEOUT_SECONDS = 3

health_router = APIRouter(prefix="/health", tags=["health"])


@health_router.get("")
async def liveness(app_settings: Settings = Depends(get_settings)):
    return {"status": "ok", "app_version": app_settings.APP_VERSION}


async def _database_responds(request: Request) -> None:
    async with request.app.db_client() as session:
        await session.execute(text("SELECT 1"))


@health_router.get("/ready")
async def readiness(request: Request):
    try:
        await asyncio.wait_for(_database_responds(request), timeout=DATABASE_CHECK_TIMEOUT_SECONDS)
    except Exception as error:
        logger.warning("readiness_check_failed", reason=type(error).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )
    return {"status": "ready", "database": "ok"}
