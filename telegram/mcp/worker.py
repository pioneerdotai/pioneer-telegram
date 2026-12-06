"""Start the upstream MCP runner and attach session health observers."""

import asyncio
import json
import os
from contextlib import suppress

from telethon.errors import AuthKeyNotFound, RPCError, UnauthorizedError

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
                async with asyncio.timeout(15):
                    try:
                        await original_connect(label, client)
                    except RuntimeError:
                        status = await verify_authorization(client)
                    else:
                        status = SessionStatus.ACTIVE
            except REVOKED_ERRORS + (UnauthorizedError,):
                status = SessionStatus.REVOKED
            except (AuthKeyNotFound, OSError, RPCError, TimeoutError):
                status = SessionStatus.DISCONNECTED
            await store_status(session_id, session, status)
            if status != SessionStatus.ACTIVE:
                runner.clients.pop(label, None)
                with suppress(OSError, RPCError):
                    await client.disconnect()
                return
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
