"""One-time setup that must finish before the Uvicorn workers start.

The container entrypoint runs it after the Alembic migrations. LangGraph's checkpointer creates
its own tables on first use; when four workers did that at once on an empty database, the
CREATE TABLE statements raced and three of the workers crashed at startup.
"""
import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from helpers.config import get_settings


async def prepare_conversation_store() -> None:
    async with AsyncPostgresSaver.from_conn_string(get_settings().database_url()) as checkpointer:
        await checkpointer.setup()


if __name__ == "__main__":
    asyncio.run(prepare_conversation_store())
