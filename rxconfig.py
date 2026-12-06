import os
from pathlib import Path

import reflex as rx
from dotenv import dotenv_values

from telegram.pioneer.dev.plugin import PioneerDevPlugin
from telegram.pioneer.frontend import PioneerFrontendPlugin
from telegram.pioneer.production.plugin import PioneerProductionPlugin

if "PIONEER_BOOTSTRAP" not in os.environ:
    local_env = dotenv_values(Path(__file__).with_name(".env"))
    for name in ("TELEGRAM_API_ID", "TELEGRAM_API_HASH"):
        if value := local_env.get(name):
            os.environ.setdefault(name, value)

app_data = os.getenv("APP_DATA")

data_dir = Path(app_data) if app_data else Path(".data")

if not app_data:
    data_dir.mkdir(exist_ok=True)

database = data_dir / "telegram.db"

config = rx.Config(
    app_name="telegram",
    show_built_with_reflex=False,
    db_url=f"sqlite:///{database}",
    async_db_url=f"sqlite+aiosqlite:///{database}",
    frontend_packages=[
        "@pioneercompany/app-sdk@0.7.1",
        "@types/react@19.3.3",
        "typescript@7.0.2",
    ],
    plugins=[
        PioneerFrontendPlugin(),
        PioneerDevPlugin(),
        PioneerProductionPlugin(),
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
        rx.plugins.RadixThemesPlugin(theme=rx.theme(accent_color="gray")),
    ]
)
