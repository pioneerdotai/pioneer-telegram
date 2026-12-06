import asyncio
from weakref import WeakKeyDictionary

import anyio
from mcp import types
from mcp.server import NotificationOptions, Server
from mcp.server.session import ServerSession
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from pioneer_app_sdk import PioneerError
from pioneer_app_sdk.asgi import authenticate_request

from telegram.mcp.process import upstream
from telegram.mcp.sessions import has_account_sessions


MCP_PATH = "/api/mcp"


class TelegramMcpServer(Server):
    def create_initialization_options(self, notification_options=None, experimental_capabilities=None):
        return super().create_initialization_options(
            notification_options or NotificationOptions(tools_changed=True),
            experimental_capabilities,
        )


server = TelegramMcpServer("pioneer-telegram")
transport = StreamableHTTPSessionManager(app=server, json_response=True)
catalogs: WeakKeyDictionary[ServerSession, bool] = WeakKeyDictionary()

EMPTY_ACCOUNTS = types.Tool(
    name="list_accounts",
    description="List connected Telegram accounts.",
    inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
)

async def watch_tool_catalogs() -> None:
    while True:
        await asyncio.sleep(5)
        if not catalogs:
            continue
        available = await has_account_sessions()
        # A client may still be opening its GET stream. Keep notifying it
        # until it has successfully fetched the new catalog.
        for session, listed_with_account in list(catalogs.items()):
            if available != listed_with_account:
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
            catalogs[session] = False
            return [EMPTY_ACCOUNTS]
        result = await client.list_tools()
        tools = list(result.tools)
        while result.nextCursor:
            result = await client.list_tools(cursor=result.nextCursor)
            tools.extend(result.tools)
        catalogs[session] = True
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
            return await client.call_tool(name, arguments)
        if name != EMPTY_ACCOUNTS.name:
            return types.CallToolResult(
                content=[types.TextContent(type="text", text="No connected Telegram accounts.")],
                isError=True,
            )
        return types.CallToolResult(
            content=[types.TextContent(type="text", text="[]")],
            structuredContent={"accounts": []},
        )


class McpEndpoint:
    async def __call__(self, scope, receive, send):
        await transport.handle_request(scope, receive, send)
