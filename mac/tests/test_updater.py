from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.updater import (
    can_self_update,
    is_newer,
    parse_release_payload,
    parse_version,
    sha256_file,
    spawn_replace_and_relaunch,
)


def case_version_comparison(_work: Path) -> list[str]:
    problems: list[str] = []
    if parse_version("v3.14.0") != (3, 14, 0):
        problems.append(f"parse_version('v3.14.0') = {parse_version('v3.14.0')}")
    if parse_version("") != (0,) or parse_version("abc") != (0,):
        problems.append("некорректная версия не дала (0,)")

    checks = [
        ("3.14.0", "3.13.1", True),
        ("3.13.10", "3.13.2", True),
        ("v3.14", "3.13.9", True),
        ("v3.8", "3.8.0", False),
        ("3.13.1", "3.13.1", False),
        ("3.12.9", "3.13.0", False),
        ("bad", "3.13.0", False),
    ]
    for latest, current, expected in checks:
        got = is_newer(latest, current)
        if got != expected:
            problems.append(f"is_newer({latest!r}, {current!r}) = {got}, ожидали {expected}")
    return problems


def case_release_payload_parsing(_work: Path) -> list[str]:
    problems: list[str] = []
    payload = {
        "tag_name": "v3.14.0",
        "html_url": "https://github.com/ErikRikka/BitShift/releases/tag/v3.14.0",
        "draft": False,
        "prerelease": False,
        "body": "Notes",
        "assets": [
            {
                "name": "BitShift.exe",
                "size": 557568,
                "browser_download_url": "https://example.com/BitShift.exe",
                "digest": "sha256:aaaa",
            },
            {
                "name": "BitShift-macOS.zip",
                "size": 62140138,
                "browser_download_url": "https://example.com/BitShift-macOS.zip",
                "digest": "sha256:74622347535E4440",
            },
        ],
    }
    info = parse_release_payload(payload)
    if info is None:
        return ["parse_release_payload вернул None"]
    if info.version != "3.14.0" or info.tag != "v3.14.0":
        problems.append(f"неверная версия: {info.version} / {info.tag}")
    if info.size != 62140138:
        problems.append(f"неверный размер: {info.size}")
    if info.sha256 != "74622347535e4440":
        problems.append(f"неверный sha256: {info.sha256!r}")
    if not info.download_url.endswith("BitShift-macOS.zip"):
        problems.append(f"неверный download_url: {info.download_url!r}")

    if parse_release_payload({**payload, "draft": True}) is not None:
        problems.append("draft не должен приниматься")
    if parse_release_payload({**payload, "prerelease": True}) is not None:
        problems.append("prerelease не должен приниматься")
    return problems


def case_can_self_update(work: Path) -> list[str]:
    problems: list[str] = []
    ok_src, reason_src = can_self_update(None)
    if ok_src or reason_src != "source":
        problems.append(f"source check: {(ok_src, reason_src)}")

    translocated = Path("/private/var/folders/xx/AppTranslocation/ABC/d/BitShift.app")
    ok_tr, reason_tr = can_self_update(translocated)
    if ok_tr or reason_tr != "translocated":
        problems.append(f"translocated check: {(ok_tr, reason_tr)}")

    writable_app = work / "BitShift.app"
    writable_app.mkdir()
    ok_wr, reason_wr = can_self_update(writable_app)
    if not ok_wr or reason_wr != "":
        problems.append(f"writable check: {(ok_wr, reason_wr)}")

    ro_dir = work / "ro"
    ro_dir.mkdir()
    ro_app = ro_dir / "BitShift.app"
    ro_app.mkdir()
    ro_dir.chmod(0o555)
    try:
        ok_ro, reason_ro = can_self_update(ro_app)
        if ok_ro or reason_ro != "readonly":
            problems.append(f"readonly check: {(ok_ro, reason_ro)}")
    finally:
        ro_dir.chmod(0o755)
    return problems


def case_sha256_and_bundle_swap(work: Path) -> list[str]:
    problems: list[str] = []
    blob = work / "sample.bin"
    payload = b"bitshift-update-payload-123456"
    blob.write_bytes(payload)
    expected_sha = hashlib.sha256(payload).hexdigest()
    if sha256_file(blob) != expected_sha:
        problems.append("sha256_file вернул неверный хеш")

    target = work / "BitShift.app"
    (target / "Contents" / "MacOS").mkdir(parents=True)
    (target / "old_marker.txt").write_text("old", encoding="utf-8")

    tmp_dir = work / "tmp-update"
    new_app = tmp_dir / "extracted" / "BitShift.app"
    (new_app / "Contents" / "MacOS").mkdir(parents=True)
    (new_app / "new_marker.txt").write_text("new", encoding="utf-8")

    dummy = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"])
    swap_proc = spawn_replace_and_relaunch(
        target, new_app, tmp_dir, pid=dummy.pid, relaunch=False
    )
    dummy.wait(timeout=5)
    rc = swap_proc.wait(timeout=10)
    if rc != 0:
        problems.append(f"скрипт замены завершился с кодом {rc}")
    if not (target / "new_marker.txt").exists():
        problems.append("новый бандл не встал на место старого")
    if (target / "old_marker.txt").exists():
        problems.append("остался старый бандл")
    if (work / "BitShift.app.old").exists():
        problems.append("остался бэкап BitShift.app.old")
    if tmp_dir.exists():
        problems.append("не удалилась временная папка обновления")
    return problems


def run_case(name: str, fn) -> bool:
    work = Path(tempfile.mkdtemp(prefix="тест-обновления-"))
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
        ("сравнение версий", case_version_comparison),
        ("разбор ответа GitHub Releases", case_release_payload_parsing),
        ("проверка прав на самообновление", case_can_self_update),
        ("sha256 и атомарная подмена .app", case_sha256_and_bundle_swap),
    ]
    print("Автообновление\n")
    results = [run_case(name, fn) for name, fn in cases]
    print(f"\nПройдено {results.count(True)} из {len(results)}")
    return 1 if results.count(False) else 0


if __name__ == "__main__":
    raise SystemExit(main())
