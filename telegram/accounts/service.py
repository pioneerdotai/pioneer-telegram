import asyncio
import json

from telethon import TelegramClient, functions, utils

from telegram.accounts import repository
from telegram.mcp.process import upstream
from telegram.sessions.client import REVOKED_ERRORS, login_client
from telegram.storage.models import SessionStatus


class AccountActionError(Exception):
    """An account action that cannot run in the current state."""


async def save_account(
    client: TelegramClient, creator_id: str, expected_account_id: int | None
) -> None:
    profile = await client.get_me()
    if profile is None:
        raise ValueError("Telegram did not return an authorized account.")
    values: dict[str, object] = {
        "display_name": utils.get_display_name(profile) or profile.username or str(profile.id),
        "first_name": profile.first_name,
        "last_name": profile.last_name,
        "username": profile.username,
        "phone": profile.phone,
        "premium": bool(profile.premium),
        "data": json.loads(profile.to_json()),
    }
    async with upstream.lock:
        await repository.store_authorized_session(
            profile.id, values, client.session.save(), creator_id, expected_account_id
        )


async def manage_account(account_id: int, action: str) -> str:
    async with upstream.lock:
        account = await repository.account_with_sessions(account_id)
        if account is None:
            raise AccountActionError("This Telegram account is no longer available.")
        phone, sessions = account
        connected = any(status == SessionStatus.ACTIVE for _, _, status in sessions)

        if action == "sign_in":
            if sessions:
                raise AccountActionError("This account is already signed in.")
            return phone or ""

        if action == "reconnect":
            if connected:
                raise AccountActionError("This account is already connected.")
            return phone or ""

        if action in ("enable", "disable"):
            if not connected:
                raise AccountActionError("Connect this account before changing MCP access.")
            await repository.set_mcp_enabled(account_id, action == "enable")
            await upstream.close()
            return ""

        if action not in ("sign_out", "delete"):
            raise ValueError("Unknown Telegram account action.")

        await upstream.close()
        for session_id, session, _ in sessions:
            try:
                async with asyncio.timeout(15), login_client(session) as client:
                    await client(functions.auth.LogOutRequest())
            except REVOKED_ERRORS:
                pass
            await repository.remove_session(session_id)

        await repository.clear_account_sessions(account_id, delete_account=action == "delete")
        return ""
