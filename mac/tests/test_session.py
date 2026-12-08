from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core.pipeline as pipeline_module
from app import Api
from core import session
from core.modes import CODEC_HEVC, MODES_BY_KEY
from core.pipeline import Pipeline, Settings, State, scan

CLIP_SECONDS = 3.0


def make_clip(path: Path, duration: float = CLIP_SECONDS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
            "-i", f"testsrc2=size=1280x720:rate=30:duration={duration}",
            "-c:v", "libx264", "-b:v", "15M", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )


def make_hevc_result(src: Path, dst: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-c:v", "hevc_videotoolbox", "-b:v", "2M", "-tag:v", "hvc1",
            str(dst),
        ],
        check=True,
    )


def case_session_save_load_clear(work: Path) -> list[str]:
    problems: list[str] = []
    spath = work / "session.json"

    if session.load(spath) is not None:
        problems.append("несуществующая сессия не вернула None")

    data = {"version": 1, "active": True, "folders": [str(work)], "encoded_unverified": []}
    if not session.save(data, spath):
        problems.append("session.save вернул False")
    loaded = session.load(spath)
    if loaded != data:
        problems.append(f"прочитано не то: {loaded} != {data}")

    session.save({"version": 1, "active": False, "folders": [str(work)]}, spath)
    if session.load(spath) is not None:
        problems.append("неактивная сессия должна возвращать None")

    session.clear(spath)
    if spath.exists():
        problems.append("session.clear не удалил файл")
    return problems


def case_resume_verify_skips_reencode(work: Path) -> list[str]:
    src = work / "A.mp4"
    dst = work / "A_v2.mp4"
    make_clip(src)
    make_hevc_result(src, dst)

    settings = Settings(
        mode=MODES_BY_KEY["arc"],
        codec=CODEC_HEVC,
        folder=work,
        jobs=1,
        use_staging=False,
        trash_originals=False,
    )
    todo, skipped = scan(settings, resume_verify={src})
    problems: list[str] = []
    if len(todo) != 1 or skipped:
        return [f"неверный scan при resume_verify: todo={len(todo)}, skipped={len(skipped)}"]
    if todo[0].encoded != dst or todo[0].state is not State.ENCODED:
        problems.append(f"job не помечен как уже закодированный: encoded={todo[0].encoded}, state={todo[0].state}")

    real_run_encode = pipeline_module.run_encode

    def forbidden(*_args, **_kwargs):
        raise AssertionError("run_encode не должен вызываться для уже закодированного файла")

    pipeline_module.run_encode = forbidden
    try:
        done = Pipeline(settings, todo).run()
    finally:
        pipeline_module.run_encode = real_run_encode

    if done[0].state is not State.DONE:
        problems.append(f"ожидали State.DONE, получили {done[0].state}: {done[0].message}")
    if done[0].report is None or not done[0].report.ok:
        problems.append("проверка не оставила успешный отчёт")
    return problems


def case_api_restore_cleanup_and_dismiss(work: Path) -> list[str]:
    problems: list[str] = []
    folder = work / "clips"
    spath = work / "session.json"

    a = folder / "A.mp4"
    b = folder / "B.mp4"
    c = folder / "C.mp4"
    make_clip(a)
    make_clip(b)
    make_clip(c)

    b_v2 = folder / "B_v2.mp4"
    make_hevc_result(b, b_v2)

    c_v2 = folder / "C_v2.mp4"
    c_v2.write_bytes(b"\x00" * 128)  # недописанный файл из encoding_now

    session.save({
        "version": 1,
        "active": True,
        "folders": [str(folder)],
        "files": [],
        "deselected": [],
        "mode": "arc",
        "codec": "hevc",
        "audio": "aac",
        "recursive": True,
        "trash": False,
        "measure_quality": False,
        "eject_after": False,
        "shutdown_after": True,
        "encoded_unverified": [str(b)],
        "encoding_now": [str(c)],
        "done_files": [],
    }, spath)

    api = Api(session_path=spath)
    if c_v2.exists():
        problems.append("недописанный файл из encoding_now не удалён при восстановлении")
    if api.resume_info != {"to_encode": 2, "to_verify": 1, "total": 3}:
        problems.append(f"неверный resume_info: {api.resume_info}")
    if not api.shutdown_after:
        problems.append("shutdown_after не восстановился из сессии")

    st = api.dismiss_session()
    if spath.exists():
        problems.append("dismiss_session не удалил session.json")
    if st.get("resume") is not None or api.resume_info is not None:
        problems.append("dismiss_session не сбросил resume_info")

    # Если внешний диск/папка временно отсутствуют — session.json нельзя удалять
    missing_dir = work / "unplugged"
    session.save({
        "version": 1,
        "active": True,
        "folders": [str(missing_dir)],
        "files": [],
        "mode": "arc",
        "codec": "hevc",
    }, spath)
    api2 = Api(session_path=spath)
    if api2.resume_info is not None:
        problems.append("при отсутствующей папке не должно быть resume_info")
    if not spath.exists():
        problems.append("при отключённом диске удалился session.json")
    return problems


def run_case(name: str, fn) -> bool:
    work = Path(tempfile.mkdtemp(prefix="тест-сессии-"))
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
        ("сохранение, загрузка и очистка session.json", case_session_save_load_clear),
        ("восстановление пропускает повторное кодирование", case_resume_verify_skips_reencode),
        ("Api восстанавливает сессию, чистит недописанное и сбрасывает", case_api_restore_cleanup_and_dismiss),
    ]
    print("Возобновление сессии\n")
    results = [run_case(name, fn) for name, fn in cases]
    print(f"\nПройдено {results.count(True)} из {len(results)}")
    return 1 if results.count(False) else 0


if __name__ == "__main__":
    raise SystemExit(main())
