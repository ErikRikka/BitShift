from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .config import (
    APP_NAME,
    APP_VERSION,
    BUNDLED_TOOLS_SUBDIR,
    UPDATE_API_URL,
    UPDATE_ASSET_NAME,
    UPDATE_CHECK_TIMEOUT,
)
from .tools import is_frozen


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag: str
    html_url: str
    download_url: str
    size: int = 0
    sha256: str = ""
    notes: str = ""


def parse_version(raw: str) -> tuple[int, ...]:
    text = (raw or "").strip().lstrip("vV")
    if not text:
        return (0,)
    parts: list[int] = []
    for chunk in text.split("."):
        m = re.match(r"^(\d+)", chunk.strip())
        if not m:
            return (0,)
        parts.append(int(m.group(1)))
    return tuple(parts) if parts else (0,)


def is_newer(latest: str, current: str) -> bool:
    a = parse_version(latest)
    b = parse_version(current)
    width = max(len(a), len(b))
    a_pad = a + (0,) * (width - len(a))
    b_pad = b + (0,) * (width - len(b))
    return a_pad > b_pad


def parse_release_payload(
    data: dict[str, Any], *, asset_name: str = UPDATE_ASSET_NAME
) -> ReleaseInfo | None:
    if not isinstance(data, dict):
        return None
    if data.get("draft") or data.get("prerelease"):
        return None
    tag = str(data.get("tag_name") or "").strip()
    if not tag:
        return None

    version = tag.lstrip("vV")
    html_url = str(data.get("html_url") or "")
    notes = str(data.get("body") or "")

    download_url = ""
    size = 0
    sha256 = ""
    for asset in data.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        if asset.get("name") == asset_name:
            download_url = str(asset.get("browser_download_url") or "")
            try:
                size = int(asset.get("size") or 0)
            except (TypeError, ValueError):
                size = 0
            digest = str(asset.get("digest") or "")
            if digest.lower().startswith("sha256:"):
                sha256 = digest.split(":", 1)[1].strip().lower()
            break

    return ReleaseInfo(
        version=version,
        tag=tag,
        html_url=html_url,
        download_url=download_url,
        size=size,
        sha256=sha256,
        notes=notes,
    )


def current_bundle_path() -> Path | None:
    if not is_frozen():
        return None
    bundle = Path(sys.executable).resolve().parent.parent.parent
    if bundle.suffix == ".app" and bundle.is_dir():
        return bundle
    return None


def can_self_update(bundle: Path | None = None) -> tuple[bool, str]:
    target = bundle if bundle is not None else current_bundle_path()
    if target is None:
        return False, "source"
    if "/AppTranslocation/" in str(target):
        return False, "translocated"
    if not os.access(target.parent, os.W_OK):
        return False, "readonly"
    return True, ""


def fetch_latest(
    *,
    current_version: str = APP_VERSION,
    api_url: str = UPDATE_API_URL,
    timeout: int = UPDATE_CHECK_TIMEOUT,
) -> ReleaseInfo | None:
    try:
        proc = subprocess.run(
            [
                "/usr/bin/curl",
                "-fsSL",
                "--max-time", str(timeout),
                "-H", "Accept: application/vnd.github+json",
                "-H", f"User-Agent: {APP_NAME}/{current_version}",
                api_url,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout + 5,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UpdateError(f"не удалось проверить обновления: {exc}") from exc

    if proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"код {proc.returncode}"
        raise UpdateError(f"ошибка запроса обновлений: {err[:180]}")

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise UpdateError(f"некорректный ответ GitHub API: {exc}") from exc

    info = parse_release_payload(data)
    if info is None:
        return None
    if not is_newer(info.version, current_version):
        return None
    return info


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def download_and_extract(
    release: ReleaseInfo,
    *,
    on_progress: Callable[[float], None] | None = None,
) -> tuple[Path, Path]:
    if not release.download_url:
        raise UpdateError("в релизе нет архива для macOS")

    tmp_dir = Path(tempfile.mkdtemp(prefix="bitshift-update-"))
    zip_path = tmp_dir / UPDATE_ASSET_NAME
    extract_dir = tmp_dir / "extracted"

    try:
        proc = subprocess.Popen(
            [
                "/usr/bin/curl",
                "-fsSL",
                "--connect-timeout", "15",
                "-H", f"User-Agent: {APP_NAME}/{APP_VERSION}",
                "-o", str(zip_path),
                release.download_url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        while proc.poll() is None:
            if on_progress is not None and release.size > 0:
                try:
                    got = zip_path.stat().st_size
                except OSError:
                    got = 0
                on_progress(min(0.99, max(0.0, got / release.size)))
            time.sleep(0.15)

        stderr_text = proc.stderr.read().strip() if proc.stderr is not None else ""
        if proc.returncode != 0:
            raise UpdateError(
                f"не удалось скачать обновление: {stderr_text[:180] or f'код {proc.returncode}'}"
            )
        if not zip_path.is_file() or zip_path.stat().st_size == 0:
            raise UpdateError("скачанный архив пустой")
        if release.size > 0 and zip_path.stat().st_size != release.size:
            raise UpdateError("размер скачанного архива не совпал")
        if release.sha256:
            actual = sha256_file(zip_path).lower()
            if actual != release.sha256.lower():
                raise UpdateError("контрольная сумма архива не совпала")

        if on_progress is not None:
            on_progress(1.0)

        extract_dir.mkdir(parents=True, exist_ok=True)
        unpack = subprocess.run(
            ["/usr/bin/ditto", "-x", "-k", str(zip_path), str(extract_dir)],
            capture_output=True,
            text=True,
        )
        if unpack.returncode != 0:
            raise UpdateError(
                f"не удалось распаковать архив: {(unpack.stderr or '').strip()[:180]}"
            )

        new_app = extract_dir / f"{APP_NAME}.app"
        launcher = new_app / "Contents" / "MacOS" / APP_NAME
        ffmpeg = new_app / "Contents" / "Resources" / BUNDLED_TOOLS_SUBDIR / "ffmpeg"
        if not new_app.is_dir() or not os.access(launcher, os.X_OK) or not ffmpeg.is_file():
            raise UpdateError("внутри архива повреждён бандл приложения")

        subprocess.run(
            ["/usr/bin/xattr", "-dr", "com.apple.quarantine", str(new_app)],
            capture_output=True,
        )
        return new_app, tmp_dir
    except Exception as exc:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if isinstance(exc, UpdateError):
            raise
        raise UpdateError(str(exc)) from exc


_SWAP_SCRIPT = """
TARGET="$1"
NEW_APP="$2"
TMP_DIR="$3"
PID="$4"
RELAUNCH="$5"
if [ -n "$PID" ]; then
  i=0
  while kill -0 "$PID" 2>/dev/null && [ "$i" -lt 100 ]; do
    sleep 0.1
    i=$((i + 1))
  done
fi
BACKUP="${TARGET}.old"
rm -rf "$BACKUP"
if mv "$TARGET" "$BACKUP"; then
  if mv "$NEW_APP" "$TARGET"; then
    rm -rf "$BACKUP"
    rm -rf "$TMP_DIR"
    if [ "$RELAUNCH" = "1" ]; then
      open "$TARGET"
    fi
  else
    mv "$BACKUP" "$TARGET" 2>/dev/null || true
    rm -rf "$TMP_DIR"
    exit 1
  fi
else
  rm -rf "$TMP_DIR"
  exit 1
fi
"""


def spawn_replace_and_relaunch(
    target_bundle: Path,
    new_app: Path,
    tmp_dir: Path,
    *,
    pid: int | None = None,
    relaunch: bool = True,
) -> subprocess.Popen:
    wait_pid = str(os.getpid() if pid is None else pid)
    relaunch_flag = "1" if relaunch else "0"
    return subprocess.Popen(
        [
            "/bin/sh",
            "-c",
            _SWAP_SCRIPT,
            "bitshift-updater",
            str(target_bundle),
            str(new_app),
            str(tmp_dir),
            wait_pid,
            relaunch_flag,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )
