"""Start the upstream MCP runner and attach session health observers."""

import asyncio
import json
import os

from telegram.sessions.client import REVOKED_ERRORS
from telegram.sessions.health import observe, store_status, verify_authorization
from telegram.storage.models import SessionStatus


async def main() -> None:
    from telegram_mcp import runner

    session_ids = json.loads(os.environ["PIONEER_TELEGRAM_SESSION_IDS"])
    original_connect = runner._connect_authorized_client
    tasks = []
    async with asyncio.TaskGroup() as observers:
        async def connect(label, client):
            session_id = session_ids[label]
            session = os.environ[f"TELEGRAM_SESSION_STRING_{label}"]
            try:
                await original_connect(label, client)
            except REVOKED_ERRORS:
                await store_status(session_id, session, SessionStatus.REVOKED)
                raise
            except Exception:
                await store_status(session_id, session, await verify_authorization(client))
                raise
            await store_status(session_id, session, SessionStatus.ACTIVE)
            tasks.append(observers.create_task(observe(session_id, session, client)))

        runner._connect_authorized_client = connect
        try:
            await runner._main()
        finally:
            runner._connect_authorized_client = original_connect
            for task in tasks:
                task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
