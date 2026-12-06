#!/bin/sh
set -eu
# Install with the lock on the target Linux architecture and Python minor version.
test "$(uname -s)" = Linux
target="$1"
mkdir -p "$target"
UV_PROJECT_ENVIRONMENT="$target/venv" uv sync --locked --no-dev --python 3.15.2
site=$("$target/venv/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
mkdir -p "$target/python"
cp -R "$site/." "$target/python/"
