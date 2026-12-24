import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from yt_float_sub.chameleon import analyze
from yt_float_sub.config import AppConfig
from yt_float_sub.control_panel import ControlPanelWindow
from yt_float_sub.overlay_ui import SubtitleOverlayWindow


class ChameleonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.image = QImage(160, 90, QImage.Format.Format_RGB32)
        self.image.fill(QColor("black"))
        self.area = QRect(-1600, 0, 1600, 900)
        self.rect = QRect(-1600, 0, 600, 180)

    def test_uniform_background_keeps_position(self):
        for color in ("white", "black"):
            self.image.fill(QColor(color))
            self.assertEqual(analyze(self.image, self.area, self.rect, []), self.rect.topLeft())

    def test_negative_origin_and_own_text(self):
        for x in range(0, 55, 2):
            for y in range(10):
                self.image.setPixelColor(x, y, QColor("white"))
        pos = analyze(self.image, self.area, self.rect, [])
        self.assertNotEqual(pos, self.rect.topLeft())
        self.assertTrue(self.area.contains(QRect(pos, self.rect.size())))
        mask = QRect(-1600, 0, 560, 100)
        self.assertEqual(analyze(self.image, self.area, self.rect, [mask]), self.rect.topLeft())

    @patch.object(AppConfig, "save")
    @patch("yt_float_sub.overlay_ui.sample")
    def test_controls_lock_debounce_and_restore(self, sample, save):
        config = AppConfig()
        panel = ControlPanelWindow(config)
        overlay = SubtitleOverlayWindow(config)
        panel.settings_view.appearance_changed.connect(overlay.apply_appearance)
        overlay.show()
        original = overlay.pos()
        target = original + QPoint(20, 30)
        sample.return_value = target
        panel.btn_chameleon.click()
        self.assertTrue(config.chameleon)
        self.assertTrue(panel.settings_view.chk_chameleon.isChecked())
        panel.settings_view.chameleon_style.setCurrentIndex(2)
        overlay.set_subtitles("Example text", "测试")
        overlay.grab()
        self.assertEqual(overlay._word_boxes[0].display_text, "//")
        self.assertEqual(overlay._word_boxes[0].rect.x(), 16)
        self.assertFalse(overlay._primary_font().bold())
        overlay._hovered = False
        self.assertFalse(panel.btn_auto_place.isChecked())
        overlay._adapt()
        overlay._adapt()
        self.assertIsNone(overlay._candidate)
        sample.assert_not_called()
        panel.btn_auto_place.click()
        self.assertTrue(config.auto_place)
        overlay.apply_locked(True)
        overlay._adapt()
        self.assertIsNone(overlay._candidate)
        overlay.apply_locked(False)
        overlay._adapt()
        self.assertEqual(overlay.pos(), original)
        overlay._adapt()
        panel.btn_auto_place.click()
        self.assertEqual(overlay._slide.state(), overlay._slide.State.Stopped)
        self.assertIsNone(overlay._candidate)
        self.assertTrue(config.chameleon)
        panel.btn_auto_place.click()
        overlay._adapt()
        overlay._adapt()
        overlay._slide.setCurrentTime(overlay._slide.duration())
        self.assertEqual(overlay.pos(), target)
        panel.settings_view.chk_chameleon.click()
        self.assertFalse(panel.btn_chameleon.isChecked())
        self.assertEqual(overlay.pos(), original)
        self.assertFalse(overlay._scan.isActive())
        overlay.close()
        panel.hide()

    def test_hollow_neutral_glyph(self):
        from PySide6.QtGui import QPainter
        overlay = SubtitleOverlayWindow(AppConfig(chameleon=True))
        canvas = QImage(120, 120, QImage.Format_ARGB32)
        canvas.fill(0)
        painter = QPainter(canvas)
        font = painter.font()
        font.setPixelSize(90)
        font.setBold(True)
        painter.setFont(font)
        overlay._draw_outlined_text(painter, canvas.rect(), "H", QColor("red"), 0)
        painter.end()
        visible = [canvas.pixelColor(x, y) for x in range(120) for y in range(120)
                   if canvas.pixelColor(x, y).alpha()]
        self.assertTrue(visible)
        self.assertTrue(all(c.red() == c.green() == c.blue() and c.alpha() < 255 for c in visible))
        # The horizontal stroke has visible edges separated by transparent pixels.
        rows = [y for y in range(120) if canvas.pixelColor(60, y).alpha()]
        self.assertTrue(rows)
        self.assertEqual(canvas.pixelColor(60, (min(rows) + max(rows)) // 2).alpha(), 0)
