#!/bin/sh
set -eu
export PYTHONPATH="/app/runtime:/payload/python"
export PYTHONDONTWRITEBYTECODE=1
exec python3 -m telegram.production
