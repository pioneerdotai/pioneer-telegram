import json
from pathlib import Path

from reflex.config import get_config
from reflex_base import constants
from reflex_base.environment import environment
from reflex_base.plugins.base import Plugin

from telegram.pioneer.frontend import PIONEER_FRONTEND_SOURCE


class PioneerDevPlugin(Plugin):
    def get_frontend_development_dependencies(self, **context):
        return ["@types/node@26.6.11"]

    def get_static_assets(self, **context):
        if environment.REFLEX_ENV_MODE.get() != constants.Env.DEV:
            return []
        source = PIONEER_FRONTEND_SOURCE / "dev-reload.ts"
        return [(Path("pioneer/dev-reload.ts"), source.read_text(encoding="utf-8"))]

    def pre_compile(self, **context):
        if environment.REFLEX_ENV_MODE.get() != constants.Env.DEV:
            return
        target = f"http://127.0.0.1:{get_config().backend_port or 8000}"
        proxy = {
            "^/healthz(?:\\?|$)": target,
            "^/api/(?:mcp|pioneer/identity)(?:\\?|$)": target,
        }

        def configure_vite(content: str) -> str:
            server = "  server: {"
            plugins = "  plugins: ["
            if server not in content or plugins not in content:
                raise RuntimeError("The Reflex Vite config is missing the server or plugins section.")
            content = 'import pioneerDevReload from "./pioneer/dev-reload.ts";\n' + content
            content = content.replace(plugins, f"{plugins}\n    pioneerDevReload,", 1)
            return content.replace(
                server,
                f"{server}\n    proxy: {json.dumps(proxy)},\n"
                '    fs: { deny: [".env", ".env.*", "*.{crt,pem,key,p12,pfx,cer,der}", '
                '".npmrc", ".yarnrc.yml", "**/.git/**", "**/credential.json", "**/.data/**"] },',
                1,
            )

        context["add_modify_task"](constants.ReactRouter.VITE_CONFIG_FILE, configure_vite)
