"""Screen-aligned ink for a translucent Windows subtitle window."""
import ctypes as ct
import sys
from ctypes import wintypes as wt

import numpy as np
from PySide6.QtGui import QImage


def tint(frame):
    """Move toward white or black by ~64 luma levels, preserving local texture."""
    rgb = frame.astype(np.uint16)
    b, g, r = rgb.transpose(2, 0, 1)[:3]
    y = (29 * b + 150 * g + 77 * r) >> 8
    dark = y < 128
    distance = np.where(dark, 255 - y, y)
    # Each pixel moves along its own RGB-to-pole line; no region averaging.
    strength = (64 * 256 // distance)[..., None]
    pole = np.where(dark, 255, 0).astype(np.uint16)[..., None]
    result = ((rgb * (256 - strength) + pole * strength) >> 8).astype(np.uint8)
    result[..., 3] = 255
    return result


def exclude_overlay(window, enabled):
    """Keep our own glyphs out of the next frame. Restore normal capture on exit."""
    if sys.platform != "win32":
        return False
    affinity = ct.windll.user32.SetWindowDisplayAffinity
    affinity.argtypes = (wt.HWND, wt.DWORD)
    affinity.restype = wt.BOOL
    return bool(affinity(int(window.winId()), 0x11 if enabled else 0))


def texture(window):
    screen = window.screen()
    if not screen:
        return None
    offset = window.pos() - screen.geometry().topLeft()
    pixmap = screen.grabWindow(0, offset.x(), offset.y(), window.width(), window.height())
    if pixmap.isNull():
        return None
    frame = pixmap.toImage().convertToFormat(QImage.Format.Format_RGB32)
    w, h = frame.width(), frame.height()
    data = tint(np.frombuffer(frame.constBits(), np.uint8).reshape(h, w, 4))
    image = QImage(data.data, w, h, w * 4, QImage.Format.Format_RGB32).copy()
    image.setDevicePixelRatio(pixmap.devicePixelRatio())
    return image
