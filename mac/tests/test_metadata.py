from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Foundation import NSDate, NSFileCreationDate, NSFileManager, NSFileModificationDate

from core.encode import build_command, carry_timestamps, run_encode
from core.modes import CODEC_AV1, CODEC_HEVC, CODEC_PRORES
from core.probe import MediaInfo, probe

QT_DATE = "2026-06-17T12:32:35+0300"
QT_GPS = "+59.9988+030.3170/"
QT_MODEL = "iPhone 17 Pro"


def case_build_command_flags(_work: Path) -> list[str]:
    problems: list[str] = []
    info = MediaInfo(
        path=Path("in.mov"), codec="hevc", width=1920, height=1080, fps=30.0,
        pix_fmt="yuv420p",
    )
    for codec, expected_flag in (
        (CODEC_HEVC, "+faststart+use_metadata_tags"),
        (CODEC_AV1, "+faststart+use_metadata_tags"),
        (CODEC_PRORES, "+write_colr+use_metadata_tags"),
    ):
        cmd = build_command(
            info.path, Path("out.mp4"), info, codec, 8_000_000, progress=False
        )
        pairs = list(zip(cmd, cmd[1:]))
        if ("-movflags", expected_flag) not in pairs:
            problems.append(f"{codec.key}: нет -movflags {expected_flag}: {cmd}")
        for brand_tag in ("major_brand=", "minor_version=", "compatible_brands="):
            if ("-metadata", brand_tag) not in pairs:
                problems.append(f"{codec.key}: нет очистки {brand_tag}")
    return problems


def case_quicktime_tags_preserved_on_encode(work: Path) -> list[str]:
    src = work / "iphone.mov"
    dst = work / "iphone_v2.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=2",
            "-c:v", "libx264", "-b:v", "3M", "-pix_fmt", "yuv420p",
            "-metadata", f"com.apple.quicktime.creationdate={QT_DATE}",
            "-metadata", f"com.apple.quicktime.location.ISO6709={QT_GPS}",
            "-metadata", f"com.apple.quicktime.model={QT_MODEL}",
            "-movflags", "+use_metadata_tags",
            str(src),
        ],
        check=True,
    )

    info = probe(src)
    res = run_encode(src, dst, info, CODEC_HEVC, 1_500_000)
    if not res.ok:
        return [f"кодирование не удалось: {res.stderr}"]

    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", str(dst),
        ],
        text=True,
    )
    tags = (json.loads(raw).get("format") or {}).get("tags") or {}
    problems: list[str] = []
    if tags.get("com.apple.quicktime.creationdate") != QT_DATE:
        problems.append(f"потеряна дата съёмки: {tags.get('com.apple.quicktime.creationdate')!r}")
    if tags.get("com.apple.quicktime.location.ISO6709") != QT_GPS:
        problems.append(f"потерян GPS: {tags.get('com.apple.quicktime.location.ISO6709')!r}")
    if tags.get("com.apple.quicktime.model") != QT_MODEL:
        problems.append(f"потеряна модель: {tags.get('com.apple.quicktime.model')!r}")
    return problems


def case_carry_timestamps_sets_birth_and_mod(work: Path) -> list[str]:
    src = work / "src.mov"
    dst = work / "dst.mp4"
    src.write_bytes(b"src")
    dst.write_bytes(b"dst")

    birth_ts = datetime(2024, 5, 1, 12, 0, 0, tzinfo=timezone.utc).timestamp()
    mod_ts = datetime(2025, 8, 15, 18, 30, 0, tzinfo=timezone.utc).timestamp()
    os.utime(src, (mod_ts, mod_ts))
    NSFileManager.defaultManager().setAttributes_ofItemAtPath_error_(
        {
            NSFileCreationDate: NSDate.dateWithTimeIntervalSince1970_(birth_ts),
            NSFileModificationDate: NSDate.dateWithTimeIntervalSince1970_(mod_ts),
        },
        str(src),
        None,
    )

    carry_timestamps(src, dst)
    st_dst = dst.stat()
    problems: list[str] = []
    if abs(st_dst.st_mtime - mod_ts) > 1.0:
        problems.append(f"mtime не совпал: {st_dst.st_mtime} != {mod_ts}")
    got_birth = getattr(st_dst, "st_birthtime", 0.0)
    if abs(got_birth - birth_ts) > 1.0:
        problems.append(f"birthtime не перенёсся: {got_birth} != {birth_ts}")
    return problems


def run_case(name: str, fn) -> bool:
    work = Path(tempfile.mkdtemp(prefix="тест-метаданных-"))
    try:
        problems = fn(work)
    except Exception as exc:
        problems = [f"исключение: {exc!r}"]
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if problems:
        print(f"✗ {name}")
        for p in problems:
            print(f"    {p}")
        return False
    print(f"✓ {name}")
    return True


def main() -> int:
    cases = [
        ("флаги -movflags +use_metadata_tags в build_command", case_build_command_flags),
        ("сохранение даты съёмки, GPS и модели камеры при кодировании", case_quicktime_tags_preserved_on_encode),
        ("перенос Date Created и Date Modified в carry_timestamps", case_carry_timestamps_sets_birth_and_mod),
    ]
    print("Метаданные и даты съёмки\n")
    results = [run_case(name, fn) for name, fn in cases]
    print(f"\nПройдено {results.count(True)} из {len(results)}")
    return 1 if results.count(False) else 0


if __name__ == "__main__":
    raise SystemExit(main())
