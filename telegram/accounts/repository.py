from typing import TypedDict

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.dialects.sqlite import insert

from telegram.storage.db import Session
from telegram.storage.models import SessionStatus, TelegramAccount, TelegramSession


class AccountRow(TypedDict):
    id: int
    display_name: str
    username: str
    phone: str
    status: str
    connected: bool
    mcp_enabled: bool
    can_reconnect: bool


async def list_accounts() -> list[AccountRow]:
    sessions = TelegramAccount.sessions
    connected = sessions.any(TelegramSession.status == SessionStatus.ACTIVE)
    status = case(
        (~sessions.any(), "Signed out"),
        (~connected, "Reconnect required"),
        (~TelegramAccount.mcp_enabled, "MCP disabled"),
        else_="Connected",
    )
    async with Session() as db:
        rows = await db.execute(
            select(
                TelegramAccount.id, TelegramAccount.display_name, TelegramAccount.phone,
                TelegramAccount.username,
                status, connected, TelegramAccount.mcp_enabled,
                (sessions.any() & ~connected).label("can_reconnect"),
            )
            .order_by(TelegramAccount.id)
        )
        return [
            {
                "id": account_id,
                "display_name": name,
                "username": username or "",
                "phone": f"+{phone.removeprefix('+')}" if phone else "",
                "status": account_status,
                "connected": active,
                "mcp_enabled": enabled,
                "can_reconnect": can_reconnect,
            }
            for account_id, name, phone, username, account_status, active, enabled, can_reconnect in rows
        ]


async def store_authorized_session(
    telegram_user_id: int,
    profile: dict[str, object],
    session: str,
    creator_id: str,
    expected_account_id: int | None,
) -> None:
    statement = insert(TelegramAccount).values(
        telegram_user_id=telegram_user_id, created_id=creator_id, **profile
    )
    statement = statement.on_conflict_do_update(
        index_elements=[TelegramAccount.telegram_user_id],
        set_={**profile, "updated_at": func.current_timestamp()},
    ).returning(TelegramAccount.id)
    async with Session.begin() as db:
        if expected_account_id is not None:
            expected_user_id = await db.scalar(
                select(TelegramAccount.telegram_user_id).where(
                    TelegramAccount.id == expected_account_id
                )
            )
            if expected_user_id != telegram_user_id:
                raise ValueError("The signed-in user does not match the selected account.")
            await db.execute(
                delete(TelegramSession).where(
                    TelegramSession.account_id == expected_account_id,
                    TelegramSession.status != SessionStatus.ACTIVE,
                )
            )
        account_id = (await db.execute(statement)).scalar_one()
        db.add(TelegramSession(account_id=account_id, session=session))


async def account_with_sessions(
    account_id: int,
) -> tuple[str | None, list[tuple[int, str, str]]] | None:
    async with Session() as db:
        account = await db.get(TelegramAccount, account_id)
        if account is None:
            return None
        sessions = await db.execute(
            select(TelegramSession.id, TelegramSession.session, TelegramSession.status).where(
                TelegramSession.account_id == account_id,
                TelegramSession.status != SessionStatus.REVOKED,
            )
        )
        return account.phone, [(session_id, session, status) for session_id, session, status in sessions]


async def set_mcp_enabled(account_id: int, enabled: bool) -> None:
    async with Session.begin() as db:
        await db.execute(
            update(TelegramAccount).where(TelegramAccount.id == account_id)
            .values(mcp_enabled=enabled)
        )


async def remove_session(session_id: int) -> None:
    async with Session.begin() as db:
        await db.execute(delete(TelegramSession).where(TelegramSession.id == session_id))


async def clear_account_sessions(account_id: int, *, delete_account: bool) -> None:
    async with Session.begin() as db:
        await db.execute(delete(TelegramSession).where(TelegramSession.account_id == account_id))
        if delete_account:
            await db.execute(delete(TelegramAccount).where(TelegramAccount.id == account_id))
