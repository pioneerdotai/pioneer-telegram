import asyncio
import json
import re
from contextlib import suppress
from time import time

import reflex as rx
from reflex.utils.prerequisites import get_app
from sqlalchemy.exc import SQLAlchemyError
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    RPCError,
    SessionPasswordNeededError,
)

from telegram.accounts.repository import AccountRow, list_accounts
from telegram.accounts.service import AccountActionError, manage_account, save_account
from telegram.mcp.process import start_session_observers
from telegram.pioneer.dev.identity import verified_dev_user
from telegram.sessions.client import login_client


ACCOUNT_REFRESH_INTERVAL = 5


class AccountsState(rx.State):
    accounts: list[AccountRow] = []
    list_error: str = ""
    action_error: str = ""
    dialog_open: bool = False
    login_phone: str = ""
    stage: str = "phone"
    error: str = ""
    busy: bool = False

    _owner_id: str = ""
    _phone: str = ""
    _code_hash: str = ""
    _login_session: str = ""
    _expires_at: float = 0.0
    _dev_proof: str = ""
    _login_account_id: int | None = None
    _pending_action: tuple[int, str] | None = None
    _account_watch_sid: str = ""

    @rx.event
    async def load_accounts(self):
        await self._refresh_accounts()

    async def _refresh_accounts(self):
        try:
            accounts = await list_accounts()
        except SQLAlchemyError:
            if not self.list_error:
                self.list_error = "Could not load Telegram accounts."
        else:
            if accounts != self.accounts:
                self.accounts = accounts
            if self.list_error:
                self.list_error = ""

    @rx.event(background=True)
    async def watch_accounts(self):
        namespace = get_app().app.event_namespace
        token = self.router.session.client_token
        sid = namespace.token_to_sid.get(token)
        if sid is None:
            return

        async with self:
            if self._account_watch_sid == sid:
                return
            self._account_watch_sid = sid

        try:
            while namespace.token_to_sid.get(token) == sid:
                await asyncio.sleep(ACCOUNT_REFRESH_INTERVAL)
                async with self:
                    if namespace.token_to_sid.get(token) != sid:
                        return
                    await self._refresh_accounts()
        finally:
            async with self:
                if self._account_watch_sid == sid:
                    self._account_watch_sid = ""

    @rx.event(background=True)
    async def observe_sessions(self):
        with suppress(SQLAlchemyError):
            await start_session_observers()

    def _reset_login(self):
        self.stage = "phone"
        self.error = ""
        self._owner_id = ""
        self._phone = ""
        self._code_hash = ""
        self._login_session = ""
        self._expires_at = 0.0

    def _pioneer_user(self) -> str | None:
        return self.router.headers.raw_headers.get("pioneer-app-user-id") or verified_dev_user(
            self._dev_proof, self.router.session.client_token
        )

    def _request_dev_identity(self):
        self.busy = True
        token = json.dumps(self.router.session.client_token)
        return rx.call_script(
            f'window.requestTelegramDevIdentity?.({token}) ?? ""',
            callback=AccountsState.receive_dev_identity,
        )

    @rx.event
    def set_dialog_open(self, opened: bool):
        if not self.busy:
            self._reset_login()
            self.login_phone = ""
            self._login_account_id = None
            self._dev_proof = ""
            self.dialog_open = opened
            if opened and not self._pioneer_user():
                return self._request_dev_identity()

    @rx.event
    def receive_dev_identity(self, proof: str):
        pending = self._pending_action
        self._pending_action = None
        self._dev_proof = proof
        self.busy = False
        if pending:
            if self._pioneer_user():
                return AccountsState.account_action(*pending)
            self.action_error = "Open this app in Pioneer to manage Telegram accounts."

    @rx.event
    async def account_action(self, account_id: int, action: str):
        if self.busy or action not in ("sign_in", "reconnect", "sign_out", "enable", "disable", "delete"):
            return
        self.action_error = ""
        if not self._pioneer_user():
            self._pending_action = (account_id, action)
            yield self._request_dev_identity()
            return
        self.busy = True
        yield
        try:
            # The account list and MCP share this installation's accounts.
            phone = await manage_account(account_id, action)
            if action in ("sign_in", "reconnect"):
                self._reset_login()
                self.login_phone = f"+{phone.removeprefix('+')}" if phone else ""
                self._login_account_id = account_id
                self.dialog_open = True
        except AccountActionError as error:
            self.action_error = str(error)
        except SQLAlchemyError:
            self.action_error = "Could not save the account change. Try again."
        except (RPCError, OSError, ValueError, TimeoutError):
            self.action_error = "Could not update this Telegram account. Check the connection and try again."
        finally:
            self.busy = False
        if action not in ("sign_in", "reconnect"):
            yield AccountsState.load_accounts
            yield AccountsState.observe_sessions

    @rx.event
    async def submit_login(self, form: dict[str, str]):
        if not self.dialog_open or self.busy or self.stage not in form:
            return
        creator_id = self._pioneer_user()
        if not creator_id:
            self.error = "Open this app in Pioneer to connect a Telegram account."
            return
        if self.stage != "phone" and (
            creator_id != self._owner_id or time() >= self._expires_at
        ):
            self._reset_login()
            self.error = "This sign-in attempt expired. Request a new code."
            return

        self.busy = True
        self.error = ""
        yield
        completed = False
        try:
            if self.stage == "phone":
                phone = re.sub(r"[\s()-]", "", form["phone"])
                phone = "+" + phone.removeprefix("+")
                if not re.fullmatch(r"\+[1-9][0-9]{6,14}", phone):
                    self.error = "Enter a phone number with its country code."
                    return
                async with login_client() as client:
                    sent = await client.send_code_request(phone)
                    self._code_hash = sent.phone_code_hash
                    self._login_session = client.session.save()
                self._phone = phone
                self._owner_id = creator_id
                self._expires_at = time() + 300
                self.stage = "code"
                return

            async with login_client(self._login_session) as client:
                if self.stage == "code":
                    try:
                        await client.sign_in(
                            phone=self._phone,
                            code=form["code"].strip(),
                            phone_code_hash=self._code_hash,
                        )
                    except SessionPasswordNeededError:
                        self.stage = "password"
                        return
                else:
                    await client.sign_in(password=form["password"])
                await save_account(client, creator_id, self._login_account_id)
                completed = True
        except PhoneNumberInvalidError:
            self.error = "Telegram rejected this phone number."
        except PhoneCodeInvalidError:
            self.error = "That code is incorrect. Try again."
        except PhoneCodeExpiredError:
            self._reset_login()
            self.error = "The code expired. Request a new code."
        except PasswordHashInvalidError:
            self.error = "That password is incorrect. Try again."
        except FloodWaitError as error:
            self.error = f"Telegram asked you to wait {error.seconds} seconds before retrying."
        except (RPCError, OSError, ValueError, SQLAlchemyError):
            self.error = "Could not connect the account. Check the Telegram configuration and try again."
        finally:
            self.busy = False

        if completed:
            self._reset_login()
            self.login_phone = ""
            self._login_account_id = None
            self.dialog_open = False
            yield AccountsState.load_accounts
            yield AccountsState.observe_sessions
