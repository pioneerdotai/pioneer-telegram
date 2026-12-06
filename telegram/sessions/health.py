import asyncio

from sqlalchemy import update
from telethon import functions
from telethon.errors import RPCError

from telegram.sessions.client import REVOKED_ERRORS
from telegram.storage.db import Session
from telegram.storage.models import SessionStatus, TelegramSession


PROBE_INTERVAL = 60


async def store_status(session_id: int, session: str, status: SessionStatus) -> None:
    async with Session.begin() as db:
        await db.execute(
            update(TelegramSession)
            .where(
                TelegramSession.id == session_id,
                TelegramSession.session == session,
                TelegramSession.status.not_in([status, SessionStatus.REVOKED]),
            )
            .values(status=status)
        )


async def verify_authorization(client) -> SessionStatus:
    if not client.is_connected():
        return SessionStatus.DISCONNECTED
    try:
        await asyncio.wait_for(client(functions.updates.GetStateRequest()), timeout=10)
    except REVOKED_ERRORS:
        return SessionStatus.REVOKED
    except (OSError, RPCError, TimeoutError):
        return SessionStatus.DISCONNECTED
    return SessionStatus.ACTIVE


async def observe(session_id: int, session: str, client) -> None:
    status = SessionStatus.ACTIVE
    while status != SessionStatus.REVOKED:
        if client.is_connected():
            try:
                await asyncio.wait_for(asyncio.shield(client.disconnected), PROBE_INTERVAL)
            except TimeoutError:
                pass
            except REVOKED_ERRORS:
                await store_status(session_id, session, SessionStatus.REVOKED)
                return
            except (OSError, RPCError):
                pass
        else:
            await asyncio.sleep(PROBE_INTERVAL)
        status = await verify_authorization(client)
        await store_status(session_id, session, status)
        if status == SessionStatus.DISCONNECTED and client.is_connected():
            await asyncio.sleep(PROBE_INTERVAL)
