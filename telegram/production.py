"""Run the packaged backend with its prebuilt Reflex frontend."""

import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    data = Path(os.environ["APP_DATA"])
    if not data.is_absolute():
        raise ValueError("APP_DATA must be absolute.")

    runtime = Path(__file__).resolve().parents[1]
    with (runtime / "packaging/telegram-api.json").open() as file:
        credentials = json.load(file)
    for name in ("TELEGRAM_API_ID", "TELEGRAM_API_HASH"):
        os.environ[name] = credentials[name]

    os.environ.update(
        REFLEX_ENV_MODE="prod",
        REFLEX_STATES_WORKDIR=str(data / "reflex-state"),
        REFLEX_TELEMETRY_ENABLED="false",
    )

    import uvicorn
    from reflex.utils.exec import get_app_instance
    from reflex_base.environment import environment

    environment.REFLEX_SKIP_COMPILE.set(True)
    environment.REFLEX_MOUNT_FRONTEND_COMPILED_APP.set(True)

    # Reflex may regenerate backend metadata while loading its state schema.
    # Give it a writable workdir while serving the immutable frontend in place.
    with TemporaryDirectory(prefix="telegram-reflex-") as directory:
        web = Path(directory)
        packaged_web = runtime / ".web"
        (web / "backend").mkdir()
        for metadata in ("bundled_libraries.json", "stateful_pages.json"):
            shutil.copyfile(packaged_web / "backend" / metadata, web / "backend" / metadata)
        shutil.copyfile(packaged_web / "routes.json", web / "routes.json")
        (web / "build").symlink_to(packaged_web / "build", target_is_directory=True)
        os.environ["REFLEX_WEB_WORKDIR"] = str(web)
        uvicorn.run(get_app_instance(), factory=True, host="0.0.0.0", port=3000)


if __name__ == "__main__":
    main()
