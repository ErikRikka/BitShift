from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .config import SESSION_PATH
from .pipeline import Job, State


def load(path: Path = SESSION_PATH) -> dict[str, Any] | None:
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not data.get("active"):
        return None
    return data


def save(data: dict[str, Any], path: Path = SESSION_PATH) -> bool:
    tmp = path.with_suffix(".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    return True


def clear(path: Path = SESSION_PATH) -> None:
    for target in (path, path.with_suffix(".tmp")):
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass


def snapshot(
    *,
    folders: list[Path],
    files: list[Path],
    deselected: set[Path],
    mode: str,
    codec: str,
    audio: str,
    recursive: bool,
    trash: bool,
    measure_quality: bool,
    eject_after: bool,
    shutdown_after: bool,
    jobs: list[Job],
) -> dict[str, Any]:
    selected = [j for j in jobs if j.src not in deselected]
    encoded_unverified = [
        str(j.src) for j in selected
        if j.state in {State.ENCODED, State.VERIFYING, State.VERIFIED, State.STOPPED}
        and j.report is None
        and j.encoded is not None
        and j.encoded == j.final_dst
        and j.final_dst.exists()
    ]
    encoding_now = [
        str(j.src) for j in selected if j.state is State.ENCODING
    ]
    done_files = [
        str(j.src) for j in selected if j.state in (State.DONE, State.TRASHED)
    ]
    remaining = sum(
        1 for j in selected
        if j.state not in {State.DONE, State.TRASHED, State.SKIPPED, State.FAILED}
    )

    return {
        "version": 1,
        "active": remaining > 0,
        "folders": [str(p) for p in folders],
        "files": [str(p) for p in files],
        "deselected": [str(p) for p in sorted(deselected)],
        "mode": mode,
        "codec": codec,
        "audio": audio,
        "recursive": bool(recursive),
        "trash": bool(trash),
        "measure_quality": bool(measure_quality),
        "eject_after": bool(eject_after),
        "shutdown_after": bool(shutdown_after),
        "encoded_unverified": encoded_unverified,
        "encoding_now": encoding_now,
        "done_files": done_files,
    }
