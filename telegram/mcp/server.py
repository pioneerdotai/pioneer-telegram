import asyncio
from contextlib import suppress
from weakref import WeakKeyDictionary

import anyio
from mcp import types
from mcp.server import NotificationOptions, Server
from mcp.server.session import ServerSession
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from pioneer_app_sdk import PioneerError
from pioneer_app_sdk.asgi import authenticate_request

from telegram.mcp.process import upstream
from telegram.mcp.sessions import account_sessions


MCP_PATH = "/api/mcp"


class TelegramMcpServer(Server):
    def create_initialization_options(self, notification_options=None, experimental_capabilities=None):
        return super().create_initialization_options(
            notification_options or NotificationOptions(tools_changed=True),
            experimental_capabilities,
        )


server = TelegramMcpServer("pioneer-telegram")
transport = StreamableHTTPSessionManager(app=server, json_response=True)
catalogs: WeakKeyDictionary[ServerSession, frozenset[int]] = WeakKeyDictionary()

EMPTY_ACCOUNTS = types.Tool(
    name="list_accounts",
    description="List connected Telegram accounts.",
    inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
)

async def watch_tool_catalogs() -> None:
    while True:
        await asyncio.sleep(5)
        if not catalogs and upstream.task is None:
            continue
        async with upstream.lock:
            sessions = await account_sessions()
            if upstream.task is not None and sessions != upstream.sessions:
                with suppress(RuntimeError):
                    await upstream.current(sessions)
        session_ids = frozenset(session_id for session_id, _ in sessions.values())
        # A client may still be opening its GET stream. Keep notifying it
        # until it has successfully fetched the new catalog.
        for session, listed_session_ids in list(catalogs.items()):
            if session_ids != listed_session_ids:
                try:
                    await session.send_tool_list_changed()
                except (anyio.ClosedResourceError, anyio.BrokenResourceError):
                    catalogs.pop(session, None)


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    async with upstream.lock:
        client = await upstream.current()
        session = server.request_context.session
        if client is None:
            catalogs[session] = frozenset()
            return [EMPTY_ACCOUNTS]
        result = await client.list_tools()
        tools = list(result.tools)
        while result.nextCursor:
            result = await client.list_tools(cursor=result.nextCursor)
            tools.extend(result.tools)
        catalogs[session] = frozenset(session_id for session_id, _ in upstream.sessions.values())
        return tools


@server.call_tool(validate_input=False)
async def call_tool(name: str, arguments: dict) -> types.CallToolResult:
    request = server.request_context.request
    try:
        authenticate_request(request.state.pioneer_context, request.scope)
    except PioneerError:
        return types.CallToolResult(
            content=[types.TextContent(type="text", text="Pioneer user required.")],
            isError=True,
        )
    async with upstream.lock:
        client = await upstream.current()
        if client is not None:
            account = arguments.get("account")
            if isinstance(account, str) and account.lower() not in upstream.sessions:
                return types.CallToolResult(
                    content=[types.TextContent(
                        type="text",
                        text="This account is unavailable to MCP. Check its status in the Telegram app.",
                    )],
                    isError=True,
                )
            return await client.call_tool(name, arguments)
        if name != EMPTY_ACCOUNTS.name:
            return types.CallToolResult(
                content=[types.TextContent(
                    type="text",
                    text="No connected accounts. Open the Telegram app in Pioneer to connect or reconnect an account.",
                )],
                isError=True,
            )
        return types.CallToolResult(
            content=[types.TextContent(type="text", text="[]")],
            structuredContent={"accounts": []},
        )


class McpEndpoint:
    async def __call__(self, scope, receive, send):
        await transport.handle_request(scope, receive, send)
