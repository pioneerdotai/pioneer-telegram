from sqlalchemy import select

from telegram.storage.db import Session
from telegram.storage.models import SessionStatus, TelegramAccount, TelegramSession


MCP_SESSIONS = (
    select(TelegramSession.account_id, TelegramSession.id, TelegramSession.session)
    .join(TelegramAccount)
    .where(TelegramAccount.mcp_enabled, TelegramSession.status != SessionStatus.REVOKED)
)


async def account_sessions() -> dict[str, tuple[int, str]]:
    async with Session() as db:
        rows = await db.execute(
            MCP_SESSIONS
            .order_by(
                TelegramSession.account_id,
                (TelegramSession.status != SessionStatus.ACTIVE),
                TelegramSession.id,
            )
        )
        sessions = {}
        for account, session_id, session in rows:
            sessions.setdefault(str(account), (session_id, session))
        return sessions



async def has_account_sessions() -> bool:
    async with Session() as db:
        return bool(await db.scalar(select(MCP_SESSIONS.exists())))
