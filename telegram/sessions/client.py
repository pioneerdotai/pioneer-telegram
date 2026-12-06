import os
from contextlib import asynccontextmanager

from telethon import TelegramClient
from telethon.errors import (
    AuthKeyDuplicatedError,
    AuthKeyInvalidError,
    AuthKeyUnregisteredError,
    SessionExpiredError,
    SessionRevokedError,
)
from telethon.sessions import StringSession


REVOKED_ERRORS = (
    AuthKeyDuplicatedError, AuthKeyInvalidError, AuthKeyUnregisteredError,
    SessionExpiredError, SessionRevokedError,
)

@asynccontextmanager
async def login_client(session: str = ""):
    api_id = os.getenv("TELEGRAM_API_ID", "")
    api_hash = os.getenv("TELEGRAM_API_HASH", "")
    if not api_id.isdecimal() or not api_hash:
        raise ValueError("Telegram API credentials are missing.")
    client = TelegramClient(
        StringSession(session), int(api_id), api_hash,
        connection_retries=1, request_retries=1, flood_sleep_threshold=0,
    )
    try:
        await client.connect()
        yield client
    finally:
        await client.disconnect()
