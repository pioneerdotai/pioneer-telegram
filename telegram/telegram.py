import reflex as rx

from telegram.accounts.page import index
from telegram.accounts.state import AccountsState
from telegram.pioneer.backend import pioneer_api
from telegram.pioneer.frontend import theme_bootstrap
from telegram.storage.models import Base

rx.ModelRegistry.register(Base)


app = rx.App(
    api_transformer=pioneer_api,
    head_components=[theme_bootstrap()],
    stylesheets=["/styles.css"],
)

app.add_page(
    index,
    title="Telegram",
    on_load=[AccountsState.load_accounts, AccountsState.observe_sessions, AccountsState.watch_accounts],
)
