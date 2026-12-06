import hashlib
import hmac
import re
import secrets
from time import time

import reflex as rx
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

SECRET = secrets.token_bytes(32)
TOKEN_TTL = 15 * 60


def _signature(payload: str, reflex_token: str) -> str:
    return hmac.new(
        SECRET, f"{payload}:{reflex_token}".encode(), hashlib.sha256
    ).hexdigest()


async def dev_identity(request: Request) -> Response:
    user = getattr(request.state, "pioneer_user", None)
    if user is None or not request.app.state.pioneer_development:
        return Response(status_code=401)
    reflex_token = request.query_params.get("reflex_token", "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", reflex_token):
        return Response(status_code=400)
    payload = f"{user.id}.{int(time()) + TOKEN_TTL}"
    proof = f"{payload}.{_signature(payload, reflex_token)}"
    return JSONResponse({"proof": proof}, headers={"Cache-Control": "no-store"})


def verified_dev_user(proof: str, reflex_token: str) -> str | None:
    match = re.fullmatch(r"([A-Za-z0-9]{21})\.([0-9]{1,12})\.([a-f0-9]{64})", proof)
    if not match or not reflex_token:
        return None
    user_id, expiry, signature = match.groups()
    if time() >= int(expiry) or not hmac.compare_digest(
        signature, _signature(f"{user_id}.{expiry}", reflex_token)
    ):
        return None
    return user_id


class DevIdentityBridge(rx.Fragment):
    def add_custom_code(self) -> list[str]:
        return [
            """
if (typeof window !== "undefined") {
  window.requestTelegramDevIdentity = async (token) => {
    try {
      if (!window.__pioneerAppBaseUrl) return "";
      const app = await getPioneerClient();
      if (!app) return "";
      const url = new URL(app.url("/api/pioneer/identity"));
      url.searchParams.set("reflex_token", token);
      const response = await fetch(url, { credentials: "omit", cache: "no-store" });
      return response.ok ? (await response.json()).proof : "";
    } catch {
      return "";
    }
  };
}
"""
        ]
