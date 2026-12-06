import asyncio
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from pioneer_app_sdk import PioneerError, create_app_server_context
from pioneer_app_sdk.asgi import authenticate_service_request
from reflex.utils import migrations
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from telegram.mcp.process import start_session_observers, upstream
from telegram.mcp.server import MCP_PATH, McpEndpoint, transport, watch_tool_catalogs
from telegram.pioneer.auth import PioneerViewAuth
from telegram.pioneer.dev_identity import dev_identity


@asynccontextmanager
async def lifespan(app: Starlette):
    app.state.pioneer = None
    installed = "PIONEER_BOOTSTRAP" in os.environ
    app.state.pioneer_development = (
        not installed and Path("credential.json").is_file()
    )
    if not installed and not app.state.pioneer_development:
        yield
        return

    async with await create_app_server_context(
        development=app.state.pioneer_development
    ) as context:
        if installed:
            await asyncio.to_thread(migrations.run, "upgrade", "head")
        app.state.pioneer = context
        try:
            async with transport.run():
                catalog_watcher = asyncio.create_task(watch_tool_catalogs())
                startup = asyncio.create_task(start_session_observers()) if installed else None
                try:
                    yield
                finally:
                    catalog_watcher.cancel()
                    if startup is not None:
                        startup.cancel()
                        with suppress(asyncio.CancelledError):
                            await startup
                    with suppress(asyncio.CancelledError):
                        await catalog_watcher
        finally:
            async with upstream.lock:
                await upstream.close()


async def health(request: Request) -> Response:
    context = request.app.state.pioneer
    if context is not None:
        try:
            authenticate_service_request(context, request.scope)
        except PioneerError:
            return Response(status_code=401)
    return Response(status_code=204)


pioneer_api = Starlette(
    routes=[
        Route("/healthz", health),
        Route("/api/pioneer/identity", dev_identity),
        Route(MCP_PATH, McpEndpoint()),
    ],
    middleware=[Middleware(PioneerViewAuth)],
    lifespan=lifespan,
)
