from ipaddress import ip_address

from pioneer_app_sdk import PioneerError
from pioneer_app_sdk.asgi import authenticate_request, authenticate_service_request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from telegram.mcp.server import MCP_PATH


PIONEER_AUTH_HEADERS = {
    b"pioneer-app-execution-credential",
    b"pioneer-app-user-id",
}


class PioneerViewAuth:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        context = scope["app"].state.pioneer
        if scope["type"] == "http" and scope["path"] == MCP_PATH:
            if context is not None:
                try:
                    authenticate_service_request(context, scope)
                except PioneerError:
                    pass
                else:
                    scope.setdefault("state", {})["pioneer_context"] = context
                    await self.app(scope, receive, send)
                    return
            await Response(status_code=401)(scope, receive, send)
            return

        if context is None or (
            scope["type"] == "http" and scope["path"] == "/healthz"
        ):
            if context is None:
                scope = {
                    **scope,
                    "headers": [
                        (name, value)
                        for name, value in scope["headers"]
                        if name.lower() not in PIONEER_AUTH_HEADERS
                    ],
                }
            await self.app(scope, receive, send)
            return

        if scope["app"].state.pioneer_development and is_local_reflex_request(scope):
            await self.app(scope, receive, send)
            return

        try:
            identity = authenticate_request(context, scope)
        except PioneerError:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            else:
                await Response(status_code=401)(scope, receive, send)
            return

        scope.setdefault("state", {})["pioneer_user"] = identity.user
        # Reflex includes connection headers in its router state.
        scope = {
            **scope,
            "headers": [
                (name, value)
                for name, value in scope["headers"]
                if name.lower() != b"pioneer-app-execution-credential"
            ],
        }
        await self.app(scope, receive, send)


def is_local_reflex_request(scope: Scope) -> bool:
    client = scope.get("client")
    if client is None or any(
        name.lower() in PIONEER_AUTH_HEADERS for name, _ in scope["headers"]
    ):
        return False
    try:
        return ip_address(client[0]).is_loopback
    except ValueError:
        return False
