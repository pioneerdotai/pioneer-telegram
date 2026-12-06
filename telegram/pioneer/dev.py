import json

from reflex.config import get_config
from reflex_base import constants
from reflex_base.environment import environment
from reflex_base.plugins.base import Plugin


class PioneerDevPlugin(Plugin):
    def pre_compile(self, **context):
        if environment.REFLEX_ENV_MODE.get() != constants.Env.DEV:
            return
        target = f"http://127.0.0.1:{get_config().backend_port or 8000}"
        proxy = {
            "^/healthz(?:\\?|$)": target,
            "^/api/(?:mcp|pioneer/identity)(?:\\?|$)": target,
        }

        def add_proxy(content: str) -> str:
            anchor = "  server: {"
            if anchor not in content:
                raise RuntimeError("The Reflex Vite config does not have a server section.")
            return content.replace(
                anchor,
                f"{anchor}\n    proxy: {json.dumps(proxy)},\n"
                '    fs: { deny: [".env", ".env.*", "*.{crt,pem,key,p12,pfx,cer,der}", '
                '".npmrc", ".yarnrc.yml", "**/.git/**", "**/credential.json", "**/.data/**"] },',
                1,
            )

        context["add_modify_task"](constants.ReactRouter.VITE_CONFIG_FILE, add_proxy)
