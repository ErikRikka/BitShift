from __future__ import annotations

import math
import threading
from typing import Callable

import AppKit
from PyObjCTools import AppHelper

DOCK_CANVAS_SIZE = 256.0
_BAR_X = 24.0
_BAR_Y = 22.0
_BAR_W = 208.0
_BAR_H = 26.0
_BAR_INSET = 3.0

_TRACK_FILL = (0.06, 0.06, 0.08, 0.90)
_TRACK_BORDER = (1.0, 1.0, 1.0, 0.24)
_ACTIVE_STOPS = (
    (0x7A / 255.0, 0x3D / 255.0, 0x9E / 255.0),
    (0xDB / 255.0, 0x16 / 255.0, 0x71 / 255.0),
    (0xE8 / 255.0, 0x20 / 255.0, 0x7D / 255.0),
)
_PAUSED_STOPS = (
    (0x9A / 255.0, 0x4B / 255.0, 0x0A / 255.0),
    (0xD9 / 255.0, 0x77 / 255.0, 0x06 / 255.0),
    (0xF5 / 255.0, 0xA6 / 255.0, 0x23 / 255.0),
)


def clamp_percent(percent: float) -> int:
    """Convert a 0..1 progress fraction into an integer 0..100 safely."""
    try:
        value = float(percent)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(value):
        return 0
    return max(0, min(100, int(round(value * 100.0))))


def badge_text(percent: float, *, active: bool) -> str | None:
    """Return the Dock badge label for active progress, or None when idle."""
    if not active:
        return None
    return f"{clamp_percent(percent)}%"


def _rgba(rgb: tuple[float, float, float], alpha: float = 1.0):
    return AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(
        rgb[0], rgb[1], rgb[2], alpha
    )


def render_dock_icon(base_icon, pct: int, *, paused: bool = False):
    """Compose a 256x256 Dock icon with a rounded progress bar along the bottom."""
    size = AppKit.NSMakeSize(DOCK_CANVAS_SIZE, DOCK_CANVAS_SIZE)
    canvas = AppKit.NSImage.alloc().initWithSize_(size)
    canvas.lockFocus()
    try:
        if base_icon is not None:
            base_icon.drawInRect_fromRect_operation_fraction_(
                AppKit.NSMakeRect(0.0, 0.0, DOCK_CANVAS_SIZE, DOCK_CANVAS_SIZE),
                AppKit.NSZeroRect,
                AppKit.NSCompositingOperationSourceOver,
                1.0,
            )

        track_rect = AppKit.NSMakeRect(_BAR_X, _BAR_Y, _BAR_W, _BAR_H)
        track_radius = _BAR_H / 2.0
        track_path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            track_rect, track_radius, track_radius
        )
        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(*_TRACK_FILL).setFill()
        track_path.fill()

        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(*_TRACK_BORDER).setStroke()
        track_path.setLineWidth_(2.0)
        track_path.stroke()

        clamped = max(0, min(100, int(pct)))
        if clamped > 0:
            inner_x = _BAR_X + _BAR_INSET
            inner_y = _BAR_Y + _BAR_INSET
            inner_w = _BAR_W - 2.0 * _BAR_INSET
            inner_h = _BAR_H - 2.0 * _BAR_INSET
            inner_radius = inner_h / 2.0

            inner_rect = AppKit.NSMakeRect(inner_x, inner_y, inner_w, inner_h)
            inner_path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                inner_rect, inner_radius, inner_radius
            )

            fill_w = max(inner_h, inner_w * (clamped / 100.0))
            fill_rect = AppKit.NSMakeRect(inner_x, inner_y, fill_w, inner_h)
            fill_path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                fill_rect, inner_radius, inner_radius
            )

            stops = _PAUSED_STOPS if paused else _ACTIVE_STOPS
            colors = [_rgba(stop) for stop in stops]
            gradient = AppKit.NSGradient.alloc().initWithColors_atLocations_colorSpace_(
                colors,
                [0.0, 0.58, 1.0],
                AppKit.NSColorSpace.sRGBColorSpace(),
            )

            AppKit.NSGraphicsContext.saveGraphicsState()
            try:
                inner_path.addClip()
                gradient.drawInBezierPath_angle_(fill_path, 0.0)
            finally:
                AppKit.NSGraphicsContext.restoreGraphicsState()
    finally:
        canvas.unlockFocus()
    return canvas


class DockProgress:
    """Thread-safe controller for the macOS Dock tile progress bar and badge."""

    def __init__(self, dispatch: Callable[..., None] | None = None) -> None:
        self._lock = threading.Lock()
        self._last: tuple[bool, int, bool] | None = None
        self._dispatch = dispatch

    def update(self, percent: float, *, active: bool, paused: bool = False) -> bool:
        pct = clamp_percent(percent) if active else -1
        is_active = bool(active)
        is_paused = bool(paused) if is_active else False
        state = (is_active, pct, is_paused)

        with self._lock:
            if state == self._last:
                return False
            self._last = state

        dispatcher = self._dispatch or AppHelper.callAfter
        try:
            dispatcher(self._apply, is_active, pct, is_paused)
        except Exception:
            pass
        return True

    def clear(self) -> None:
        self.update(0.0, active=False)

    def _apply(self, active: bool, pct: int, paused: bool) -> None:
        try:
            app = AppKit.NSApplication.sharedApplication()
            if app is None:
                return
            tile = app.dockTile()
            if tile is None:
                return
            if not active:
                tile.setContentView_(None)
                tile.setBadgeLabel_(None)
                tile.display()
                return

            base = app.applicationIconImage()
            if base is not None:
                img = render_dock_icon(base, pct, paused=paused)
                tile_size = tile.size()
                w = tile_size.width or 128.0
                h = tile_size.height or 128.0
                view = AppKit.NSImageView.alloc().initWithFrame_(
                    AppKit.NSMakeRect(0.0, 0.0, w, h)
                )
                view.setImage_(img)
                tile.setContentView_(view)

            tile.setBadgeLabel_(f"{pct}%")
            tile.display()
        except Exception:
            pass
