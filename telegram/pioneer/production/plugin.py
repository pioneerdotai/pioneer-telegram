"""Resolve Reflex transport URLs against the managed App View origin."""

import os

from reflex_base import constants
from reflex_base.environment import environment
from reflex_base.plugins.base import Plugin


class PioneerProductionPlugin(Plugin):
    def pre_compile(self, **context):
        if (
            environment.REFLEX_ENV_MODE.get() != constants.Env.PROD
            or os.getenv("PIONEER_PACKAGE_BUILD") != "1"
        ):
            return

        def use_view_origin(content: str) -> str:
            hostname = "endpoint.hostname = frontend_hostname;"
            reset_port = '      endpoint.port = ""; // Assume websocket is on https port via load balancer.\n'
            replacement = f"{hostname}\n    endpoint.port = window.location.port;"
            if replacement in content and reset_port not in content:
                return content
            if content.count(hostname) != 1 or content.count(reset_port) != 1:
                raise RuntimeError("The Reflex backend URL template changed.")
            return content.replace(hostname, replacement).replace(reset_port, "")

        context["add_modify_task"]("utils/state.js", use_view_origin)
