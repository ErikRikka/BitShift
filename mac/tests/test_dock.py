from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import AppKit

from core.dock import (
    DOCK_CANVAS_SIZE,
    DockProgress,
    badge_text,
    clamp_percent,
    render_dock_icon,
)


def case_percent_and_badge(_work: Path) -> list[str]:
    problems: list[str] = []

    checks = [
        (0.0, 0),
        (0.426, 43),
        (1.0, 100),
        (1.5, 100),
        (-0.2, 0),
        (float("nan"), 0),
        (float("inf"), 0),
    ]
    for raw, expected in checks:
        got = clamp_percent(raw)
        if got != expected:
            problems.append(f"clamp_percent({raw!r}) = {got}, ожидали {expected}")

    if badge_text(0.426, active=True) != "43%":
        problems.append(f"неверный бейдж для активного состояния: {badge_text(0.426, active=True)!r}")
    if badge_text(0.5, active=False) is not None:
        problems.append("при active=False бейдж должен сбрасываться в None")
    return problems


def case_dock_progress_throttles(_work: Path) -> list[str]:
    calls: list[tuple[bool, int, bool]] = []

    def fake_dispatch(_fn, active: bool, pct: int, paused: bool) -> None:
        calls.append((active, pct, paused))

    dock = DockProgress(dispatch=fake_dispatch)
    problems: list[str] = []

    if not dock.update(0.421, active=True, paused=False):
        problems.append("первое обновление не прошло")
    if dock.update(0.424, active=True, paused=False):
        problems.append("одинаковый округлённый процент (42%) отправился повторно")
    if not dock.update(0.426, active=True, paused=False):
        problems.append("новый процент (43%) не отправился")
    if not dock.update(0.426, active=True, paused=True):
        problems.append("переключение в паузу не отправилось")
    if dock.update(0.426, active=True, paused=True):
        problems.append("повторная пауза на том же проценте не отфильтровалась")

    dock.clear()
    if dock.update(0.0, active=False):
        problems.append("повторный clear() при active=False не отфильтровался")

    expected = [
        (True, 42, False),
        (True, 43, False),
        (True, 43, True),
        (False, -1, False),
    ]
    if calls != expected:
        problems.append(f"вызовы диспетчера: {calls}, ожидали {expected}")
    return problems


def case_render_dock_icon(_work: Path) -> list[str]:
    problems: list[str] = []

    source_png = Path(__file__).resolve().parent.parent.parent / "bitshift-source.png"
    base = AppKit.NSImage.alloc().initWithContentsOfFile_(str(source_png))
    if base is None:
        base = AppKit.NSImage.alloc().initWithSize_(
            AppKit.NSMakeSize(DOCK_CANVAS_SIZE, DOCK_CANVAS_SIZE)
        )

    for pct, paused in ((0, False), (1, False), (42, False), (75, True), (100, False)):
        img = render_dock_icon(base, pct, paused=paused)
        if img is None:
            problems.append(f"render_dock_icon(..., {pct}, paused={paused}) вернул None")
            continue
        size = img.size()
        if size.width != DOCK_CANVAS_SIZE or size.height != DOCK_CANVAS_SIZE:
            problems.append(f"неверный размер иконки {size.width}×{size.height}")
        rep = AppKit.NSBitmapImageRep.imageRepWithData_(img.TIFFRepresentation())
        if rep is None:
            problems.append(f"TIFFRepresentation не дала растр для {pct}%")
            continue
        png = rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
        if not png or len(png) < 100:
            problems.append(f"пустой PNG для {pct}% (paused={paused})")
    return problems


def run_case(name: str, fn) -> bool:
    work = Path(tempfile.mkdtemp(prefix="тест-дока-"))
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
        ("округление процента и текст бейджа", case_percent_and_badge),
        ("дедупликация обновлений DockProgress", case_dock_progress_throttles),
        ("отрисовка иконки с прогресс-баром", case_render_dock_icon),
    ]
    print("Прогресс в Dock\n")
    results = [run_case(name, fn) for name, fn in cases]
    print(f"\nПройдено {results.count(True)} из {len(results)}")
    return 1 if results.count(False) else 0


if __name__ == "__main__":
    raise SystemExit(main())
