"""Assemble the frontend, runtime dependencies and manifest into one Pioneer archive."""

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import tarfile
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHES = ("amd64", "arm64")
MIB = 1024 * 1024


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def tree_digest(root: Path) -> str:
    """Match the canonical Gateway payload snapshot, including directory modes."""
    result = hashlib.sha256(b"pioneer-plugin-tree-v1\0")
    members = [("", root), *((p.relative_to(root).as_posix(), p) for p in root.rglob("*"))]
    for name, path in sorted(members, key=lambda member: member[0].encode()):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"Unsupported package member: {name}")
        key = name.encode()
        mode = path.stat().st_mode & 0o777
        result.update(struct.pack("<Q", len(key)) + key)
        if path.is_dir():
            result.update(b"d" + struct.pack("<I", mode))
        else:
            result.update(b"f" + struct.pack("<IQ", mode, path.stat().st_size))
            with path.open("rb") as file:
                while chunk := file.read(MIB):
                    result.update(chunk)
    return result.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web", type=Path, required=True, help="Reflex build directory")
    parser.add_argument("--payloads", type=Path, required=True, help="Directory containing amd64 and arm64")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "app.json").read_text())
    version = manifest["version"]
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version):
        raise SystemExit("app.json version must be x.y.z.")
    if not (args.web / "build/client/index.html").is_file():
        raise SystemExit("Build the production Reflex frontend first.")

    credentials = {name: os.environ.get(name, "") for name in ("TELEGRAM_API_ID", "TELEGRAM_API_HASH")}
    if not re.fullmatch(r"[1-9][0-9]*", credentials["TELEGRAM_API_ID"]) or not re.fullmatch(
        r"[0-9a-fA-F]{32}", credentials["TELEGRAM_API_HASH"]
    ):
        raise SystemExit("Set TELEGRAM_API_ID and TELEGRAM_API_HASH from release secrets.")

    args.output.mkdir(parents=True, exist_ok=True)
    name = f"telegram-{version}"
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary) / name
        runtime = stage / "runtime"
        runtime.mkdir(parents=True)
        for file in ("rxconfig.py", "alembic.ini"):
            shutil.copyfile(ROOT / file, runtime / file)
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
        for directory in ("telegram", "alembic"):
            shutil.copytree(ROOT / directory, runtime / directory, ignore=ignore)
        for theme in ("light", "dark"):
            icon = Path(manifest["icon"][theme])
            destination = stage / icon
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / icon, destination)
        shutil.copyfile(ROOT / ".mcp.json", stage / ".mcp.json")
        shutil.copytree(ROOT / manifest["skills"], stage / manifest["skills"], ignore=ignore)
        for directory in ("build/client", "backend"):
            shutil.copytree(args.web / directory, runtime / ".web" / directory)
        shutil.copyfile(args.web / "routes.json", runtime / ".web/routes.json")

        launcher = runtime / "packaging/start.sh"
        launcher.parent.mkdir()
        shutil.copyfile(ROOT / "packaging/start.sh", launcher)
        launcher.chmod(0o755)
        (launcher.parent / "telegram-api.json").write_text(json.dumps(credentials) + "\n")

        artifacts = manifest["runtime"]["artifacts"] = {}
        for arch in ARCHES:
            source = args.payloads / arch
            if not (source / "python/reflex").is_dir():
                raise SystemExit(f"Python dependencies are missing for {arch}.")
            path = f"payload/linux-{arch}"
            shutil.copytree(source, stage / path, symlinks=True, ignore=ignore)
            artifacts[f"linux/{arch}"] = {"path": path, "sha256": tree_digest(stage / path)}
        (stage / "app.json").write_text(json.dumps(manifest, indent=2) + "\n")

        members = list(stage.rglob("*"))
        files = [path for path in members if path.is_file()]
        sizes = [path.stat().st_size for path in files]
        if len(members) + 1 > 16_384 or max(sizes) > 256 * MIB or sum(sizes) > 1024 * MIB:
            raise SystemExit("App exceeds the Pioneer archive limits.")
        archive = args.output / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz", dereference=True) as tar:
            tar.add(stage, arcname=name)
        if archive.stat().st_size > 256 * MIB:
            archive.unlink()
            raise SystemExit("Compressed app exceeds the Pioneer archive limit.")
    archive.with_name(archive.name + ".sha256").write_text(f"{digest(archive)}  {archive.name}\n")
    print(f"Packaged {archive.name} with {len(files)} files.")


if __name__ == "__main__":
    main()
