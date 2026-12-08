from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Foundation import NSDate, NSFileCreationDate, NSFileManager, NSFileModificationDate

from core.encode import build_command, carry_timestamps, result_path, run_encode
from core.modes import CODEC_AV1, CODEC_HEVC, CODEC_PRORES
from core.probe import MediaInfo, probe
from core.qt_meta import (
    _iter_boxes,
    _pack_box,
    _scan_top_atoms,
    _shift_chunk_offsets_fixed_point,
    extract_qt_atoms,
)
from core.verify import verify_pair

QT_DATE = "2026-06-17T12:32:35+0300"
QT_GPS = "+59.9988+030.3170/"
QT_MODEL = "iPhone 17 Pro"


def case_build_command_flags(_work: Path) -> list[str]:
    problems: list[str] = []
    if result_path(Path("clip.mov"), CODEC_HEVC).name != "clip_v2.mov":
        problems.append("hevc для .mov должен выдавать *_v2.mov")
    if result_path(Path("clip.mp4"), CODEC_HEVC).name != "clip_v2.mp4":
        problems.append("hevc для .mp4 должен выдавать *_v2.mp4")
    if result_path(Path("clip.mov"), CODEC_AV1).name != "clip_v2.mp4":
        problems.append("av1 для .mov должен выдавать *_v2.mp4")

    info = MediaInfo(
        path=Path("in.mov"), codec="hevc", width=1920, height=1080, fps=30.0,
        pix_fmt="yuv420p", color_range="tv",
    )
    for codec, dst_name, expected_flag in (
        (CODEC_HEVC, "out.mp4", "+faststart+use_metadata_tags"),
        (CODEC_HEVC, "out.mov", "+faststart+write_colr+use_metadata_tags"),
        (CODEC_AV1, "out.mp4", "+faststart+use_metadata_tags"),
        (CODEC_PRORES, "out.mov", "+write_colr+use_metadata_tags"),
    ):
        cmd = build_command(
            info.path, Path(dst_name), info, codec, 8_000_000, progress=False
        )
        pairs = list(zip(cmd, cmd[1:]))
        if ("-movflags", expected_flag) not in pairs:
            problems.append(f"{codec.key} ({dst_name}): нет -movflags {expected_flag}: {cmd}")
        if ("-color_range", "tv") not in pairs:
            problems.append(f"{codec.key} ({dst_name}): потерян -color_range tv")
        for brand_tag in ("major_brand=", "minor_version=", "compatible_brands="):
            if ("-metadata", brand_tag) not in pairs:
                problems.append(f"{codec.key}: нет очистки {brand_tag}")
    return problems


def case_quicktime_tags_preserved_on_encode(work: Path) -> list[str]:
    src = work / "iphone.mov"
    dst = result_path(src, CODEC_HEVC)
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
    if ";" in tags.get("creation_time", ""):
        problems.append(f"дубль creation_time: {tags.get('creation_time')!r}")
    return problems


def _build_qt_trak_meta(items: list[tuple[bytes, bytes]]) -> bytes:
    hdlr = struct.pack(">I4s4s4s4sIII", 34, b"hdlr", b"\x00\x00\x00\x00", b"\x00\x00\x00\x00", b"mdta", 0, 0, 0) + b"\x00\x00"
    keys_entries = b"".join(struct.pack(">I4s", 8 + len(k), b"mdta") + k for k, _ in items)
    keys = struct.pack(">I4sII", 16 + len(keys_entries), b"keys", 0, len(items)) + keys_entries
    ilst_entries = bytearray()
    for idx, (_, v) in enumerate(items, 1):
        data = struct.pack(">I4sII", 16 + len(v), b"data", 1, 0) + v
        ilst_entries += struct.pack(">II", 8 + len(data), idx) + data
    ilst = _pack_box(b"ilst", bytes(ilst_entries))
    return _pack_box(b"meta", hdlr + keys + ilst)


def _inject_source_apple_log2(path: Path, trak_meta: bytes, logs_atom: bytes, colr_atom: bytes) -> None:
    raw = path.read_bytes()
    top = _scan_top_atoms(path)
    mi = next(i for i, a in enumerate(top) if a[0] == b"moov")
    di = next(i for i, a in enumerate(top) if a[0] == b"mdat")
    _t, ms, mcs, me = top[mi]
    moov_body = raw[mcs:me]

    def patch_stsd_bytes(stsd_body: bytes) -> bytes:
        entry = stsd_body[8:]
        esz, etyp = struct.unpack(">I4s", entry[:8])
        eb = entry[8:esz]
        end_pos = len(eb) - 4 if eb.endswith(b"\x00\x00\x00\x00") else len(eb)
        # Strip any existing colr so test source matches iPhone nclc(2,2,9)
        pos = 78
        kept = bytearray(eb[:78])
        while pos + 8 <= end_pos:
            sz, typ = struct.unpack(">I4s", eb[pos:pos + 8])
            if sz < 8 or pos + sz > end_pos:
                break
            if typ not in (b"colr", b"logs"):
                kept += eb[pos:pos + sz]
            pos += sz
        kept += colr_atom + logs_atom + eb[end_pos:]
        return stsd_body[:8] + _pack_box(etyp, bytes(kept)) + entry[esz:]

    def walk_chain(buf: bytes) -> bytes:
        out = bytearray()
        for typ, s, cs, e in _iter_boxes(buf):
            if typ in (b"mdia", b"minf", b"stbl"):
                out += _pack_box(typ, walk_chain(buf[cs:e]))
            elif typ == b"stsd":
                out += _pack_box(b"stsd", patch_stsd_bytes(buf[cs:e]))
            else:
                out += buf[s:e]
        return bytes(out)

    new_moov_body = bytearray()
    for typ, s, cs, e in _iter_boxes(moov_body):
        if typ == b"trak" and b"vide" in moov_body[cs:e]:
            tb = bytearray()
            for t2, s2, cs2, e2 in _iter_boxes(moov_body[cs:e]):
                if t2 == b"mdia":
                    tb += _pack_box(b"mdia", walk_chain(moov_body[cs:e][cs2:e2]))
                else:
                    tb += moov_body[cs:e][s2:e2]
            tb += trak_meta
            new_moov_body += _pack_box(b"trak", bytes(tb))
        else:
            new_moov_body += moov_body[s:e]

    body_bytes = bytes(new_moov_body)
    delta = (8 + len(body_bytes)) - (me - ms)
    if mi < di and delta:
        body_bytes = _shift_chunk_offsets_fixed_point(body_bytes, delta)
    path.write_bytes(raw[:ms] + _pack_box(b"moov", body_bytes) + raw[me:])


def case_apple_log2_and_track_meta_preserved(work: Path) -> list[str]:
    src = work / "spektra_test.mov"
    creation_time = "2026-12-08T13:02:52.000000Z"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=2",
            "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
            "-color_range", "tv", "-colorspace", "bt2020nc",
            "-metadata", f"creation_time={creation_time}",
            str(src),
        ],
        check=True,
    )
    trak_meta = _build_qt_trak_meta([
        (b"com.apple.quicktime.camera.lens_model", b"iPhone 17 Pro back triple camera 6.765mm f/1.78"),
        (b"com.apple.quicktime.camera.focal_length.35mm_equivalent", b"24"),
        (b"com.apple.quicktime.camera.lens_irisfnumber", b"F1.78"),
    ])
    logs_atom = _pack_box(b"logs", b"com.apple.apple-wide-gamut.apple-log")
    colr_atom = b"\x00\x00\x00\x12colrnclc\x00\x02\x00\x02\x00\t"
    _inject_source_apple_log2(src, trak_meta, logs_atom, colr_atom)

    dst = result_path(src, CODEC_HEVC)
    problems: list[str] = []
    if dst.suffix != ".mov":
        problems.append(f"ожидали .mov, получили {dst.name}")

    info = probe(src)
    res = run_encode(src, dst, info, CODEC_HEVC, 8_000_000)
    if not res.ok:
        return [f"кодирование не удалось: {res.stderr}"]

    report = verify_pair(info, dst, CODEC_HEVC)
    if not report.ok:
        problems.append(f"verify_pair не прошёл: {report.problems}")

    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(dst)],
        text=True,
    )
    parsed = json.loads(raw)
    tags = (parsed.get("format") or {}).get("tags") or {}
    if tags.get("creation_time") != creation_time:
        problems.append(f"creation_time={tags.get('creation_time')!r}, ожидали {creation_time!r}")
    video = next(s for s in parsed["streams"] if s["codec_type"] == "video")
    if video.get("color_range") != "tv":
        problems.append(f"color_range={video.get('color_range')!r}")

    atoms = extract_qt_atoms(dst)
    if not atoms.logs or b"com.apple.apple-wide-gamut.apple-log" not in atoms.logs:
        problems.append(f"атом logs потерян: {atoms.logs!r}")
    if not atoms.colr:
        problems.append("атом colr потерян")
    if not atoms.trak_meta or b"iPhone 17 Pro" not in atoms.trak_meta:
        problems.append("атом trak/meta потерян")

    avf = subprocess.run(
        [
            "swift", "-e",
            f"""
import Foundation
import AVFoundation
import CoreMedia
let a = AVURLAsset(url: URL(fileURLWithPath: "{dst}"))
print("creationDate=", a.creationDate?.value as Any)
for t in a.tracks where t.mediaType == .video {{
    print("trackMeta=", t.metadata.compactMap {{ $0.identifier?.rawValue }}.joined(separator: ","))
    for fd in t.formatDescriptions {{
        let ext = CMFormatDescriptionGetExtensions(fd as! CMFormatDescription) as? [String: Any] ?? [:]
        print("LogTransferFunction=", ext["LogTransferFunction"] ?? "")
        print("YCbCrMatrix=", ext["CVImageBufferYCbCrMatrix"] ?? "")
    }}
}}
""",
        ],
        capture_output=True, text=True,
    )
    out = avf.stdout
    if "LogTransferFunction= com.apple.apple-wide-gamut.apple-log" not in out:
        problems.append(f"AVFoundation не видит Apple Log 2: {out!r}")
    if "YCbCrMatrix= ITU_R_2020" not in out:
        problems.append(f"AVFoundation не видит ITU_R_2020: {out!r}")
    if "2026-12-08 13:02:52 +0000" not in out:
        problems.append(f"AVFoundation creationDate не совпал: {out!r}")
    for key in (
        "mdta/com.apple.quicktime.camera.lens_model",
        "mdta/com.apple.quicktime.camera.focal_length.35mm_equivalent",
        "mdta/com.apple.quicktime.camera.lens_irisfnumber",
    ):
        if key not in out:
            problems.append(f"AVFoundation не видит {key}: {out!r}")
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
        ("флаги -movflags и color_range в build_command и result_path", case_build_command_flags),
        ("сохранение даты съёмки, GPS и модели камеры при кодировании", case_quicktime_tags_preserved_on_encode),
        ("сохранение Apple Log 2 (logs/colr) и метаданных камеры (trak/meta)", case_apple_log2_and_track_meta_preserved),
        ("перенос Date Created и Date Modified в carry_timestamps", case_carry_timestamps_sets_birth_and_mod),
    ]
    print("Метаданные и даты съёмки\n")
    results = [run_case(name, fn) for name, fn in cases]
    print(f"\nПройдено {results.count(True)} из {len(results)}")
    return 1 if results.count(False) else 0


if __name__ == "__main__":
    raise SystemExit(main())
