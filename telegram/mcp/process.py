import asyncio
import json
import os
import sys
from contextlib import suppress
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from telegram.mcp.sessions import account_sessions


class TelegramProcess:
    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.sessions: dict[str, tuple[int, str]] = {}
        self.task: asyncio.Task | None = None
        self.ready: asyncio.Future[ClientSession] | None = None

    async def close(self) -> None:
        if self.task is not None:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
            self.task = None
            self.ready = None
            self.sessions = {}

    async def _run(self, ready: asyncio.Future[ClientSession]) -> None:
        try:
            env = {
                name: value
                for name, value in os.environ.items()
                if name in {"TELEGRAM_API_ID", "TELEGRAM_API_HASH"}
                or name.startswith("TELEGRAM_PROXY_")
            }
            if not all(env.get(name) for name in ("TELEGRAM_API_ID", "TELEGRAM_API_HASH")):
                raise ValueError("Telegram API credentials are missing.")
            data = Path(os.getenv("APP_DATA") or ".data").resolve()
            env["APP_DATA"] = str(data)
            module_root = str(Path(__file__).resolve().parents[2])
            env["PYTHONPATH"] = os.pathsep.join(
                filter(None, (module_root, os.environ.get("PYTHONPATH")))
            )
            env["XDG_STATE_HOME"] = str(data)
            env["PYTHON_DOTENV_DISABLED"] = "1"
            env["MCP_TRANSPORT"] = "stdio"
            env.update({
                f"TELEGRAM_SESSION_STRING_{account}": session
                for account, (_, session) in self.sessions.items()
            })
            env["PIONEER_TELEGRAM_SESSION_IDS"] = json.dumps({
                account: session_id for account, (session_id, _) in self.sessions.items()
            })
            parameters = StdioServerParameters(
                command=sys.executable,
                args=["-m", "telegram.mcp.worker"],
                cwd=data,
                env=env,
            )
            async with stdio_client(parameters) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    ready.set_result(client)
                    await asyncio.Future()
        except Exception:
            if not ready.done():
                ready.set_exception(RuntimeError(
                    "Telegram MCP could not start. Check the backend configuration."
                ))

    async def current(
        self, sessions: dict[str, tuple[int, str]] | None = None
    ) -> ClientSession | None:
        if sessions is None:
            sessions = await account_sessions()
        attempted: set[frozenset[int]] = set()
        while sessions:
            if sessions != self.sessions or (self.task is not None and self.task.done()):
                await self.close()
            starting = self.task is None
            if starting:
                self.sessions = sessions
                self.ready = asyncio.get_running_loop().create_future()
                self.task = asyncio.create_task(self._run(self.ready))
            assert self.ready is not None
            selection = frozenset(session_id for session_id, _ in sessions.values())
            attempted.add(selection)
            try:
                client = await asyncio.wait_for(asyncio.shield(self.ready), timeout=20)
            except (RuntimeError, TimeoutError) as error:
                await self.close()
                sessions = await account_sessions()
                if frozenset(session_id for session_id, _ in sessions.values()) in attempted:
                    if isinstance(error, TimeoutError):
                        raise RuntimeError("Telegram MCP did not start in time.") from None
                    raise
            else:
                # Check the selection after startup, when the worker probes every session.
                if not starting:
                    return client
                current_sessions = await account_sessions()
                if current_sessions == sessions:
                    return client
                sessions = current_sessions
                if frozenset(session_id for session_id, _ in sessions.values()) in attempted:
                    await self.close()
                    raise RuntimeError("Telegram account availability changed. Try again.")
        await self.close()
        return None


upstream = TelegramProcess()


async def start_session_observers() -> None:
    async with upstream.lock:
        with suppress(RuntimeError):
            await upstream.current()
