#!/bin/sh
set -eu

arch="$1"
stage=$(mktemp -d)
container=""
cleanup() {
  if [ -n "$container" ]; then
    docker rm --force "$container" >/dev/null
  fi
}
trap cleanup EXIT
(cd candidate && sha256sum --check ./*.sha256)
tar -xzf candidate/*.tar.gz -C "$stage"
set -- "$stage"/telegram-*
app="$1"
mkdir "$stage/data" "$stage/bootstrap"
chmod 0777 "$stage/data"
printf '%s\n' '{"execution_id":"AAAAAAAAAAAAAAAAAAAAA","host_api":null,"ui_base_path":"/","ui_proxy":{"credential":"7777777777777777777777777777777777777777777777777777777777777777"}}' > "$stage/bootstrap/bootstrap.json"
# The upstream Python image is the base of Pioneer Gateway's pinned Python guest.
image="python:3.15.2-slim-trixie@sha256:65a65fc7b30b06cb6df4930fd4650697cb23f4c2698ab81fc87e4b031bc36928"
container=$(docker run -d --network none --user 65532:65532 --workdir /app/runtime \
  -e HOME=/tmp -e APP_DATA=/data -e PIONEER_BOOTSTRAP=/pioneer/bootstrap.json \
  -v "$app:/app:ro" -v "$app/payload/linux-$arch:/payload:ro" \
  -v "$stage/data:/data" -v "$stage/bootstrap:/pioneer:ro" \
  "$image" /app/runtime/packaging/start.sh)

docker exec -i "$container" python3 - <<'PY'
import re
import time
from urllib.request import Request, urlopen

headers = {"pioneer-app-execution-credential": "7" * 64}

def request(path):
    return urlopen(Request("http://127.0.0.1:3000" + path, headers=headers), timeout=2)

deadline = time.monotonic() + 40
while True:
    try:
        assert request("/healthz").status == 204
        break
    except OSError:
        if time.monotonic() >= deadline:
            raise
        time.sleep(1)

headers["pioneer-app-user-id"] = "A" * 21
with request("/") as response:
    html = response.read().decode()
    assert response.status == 200 and "Telegram" in html
assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
assert assets, "Prebuilt frontend assets were not referenced"
for path in set(assets):
    with request(path) as response:
        assert response.status == 200 and response.read(1)
print("Packaged readiness, authenticated page and frontend assets verified.")
PY
