"""Publish the browser bridge and compile the early theme script for Reflex."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import reflex as rx
from reflex.config import get_config
from reflex.utils.path_ops import get_bun_path, get_node_path
from reflex.utils.prerequisites import get_web_dir
from reflex_base.plugins.base import Plugin


PIONEER_FRONTEND_SOURCE = Path(__file__).resolve().parents[2] / "frontend/pioneer"
_THEME_SCRIPT = Path("pioneer/theme-bootstrap.js")


class PioneerFrontendPlugin(Plugin):
    def get_static_assets(self, **context):
        typescript = get_web_dir().resolve() / "node_modules/typescript/bin/tsc"
        runtime = get_bun_path() or get_node_path()
        if runtime is None:
            raise RuntimeError("Building the Pioneer frontend requires Bun or Node.js.")

        with TemporaryDirectory(prefix="telegram-theme-") as directory:
            output = Path(directory) / _THEME_SCRIPT.name
            subprocess.run(
                [
                    runtime,
                    typescript,
                    "--target", "ES2022",
                    "--moduleDetection", "legacy",
                    "--strict",
                    "--noEmitOnError",
                    "--outDir", directory,
                    PIONEER_FRONTEND_SOURCE / "theme-bootstrap.ts",
                ],
                check=True,
            )
            return [
                (
                    Path("pioneer/browser.tsx"),
                    (PIONEER_FRONTEND_SOURCE / "browser.tsx").read_text(encoding="utf-8"),
                ),
                (Path("public") / _THEME_SCRIPT, output.read_text(encoding="utf-8")),
            ]


def theme_bootstrap() -> rx.Component:
    # A classic script in the head can receive the theme before React hydrates.
    return rx.el.script(src=get_config().prepend_frontend_path(f"/{_THEME_SCRIPT.as_posix()}"))
