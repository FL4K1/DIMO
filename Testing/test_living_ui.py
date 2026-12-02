"""Real Qt widgets, deterministic visual state checks; no AI or audio devices."""
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app' / 'marklv'))
from PyQt6.QtWidgets import QApplication, QWidget, QPushButton
from PyQt6.QtGui import QColor, QImage, QMouseEvent
from PyQt6.QtCore import QEvent, QPointF, Qt
import ui


class _OrbStub(QWidget):
    def set_visual_state(self, level, preferences, active=True):
        self.last = (level, preferences, active)


class LivingUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['jarvis-dimo-test'])

    def setUp(self):
        with patch.object(ui, 'PlasmaView', _OrbStub), \
             patch.object(ui.LegacyMainWindow, '_check_config', return_value=True), \
             patch.object(ui.LegacyMainWindow, '_warm_wake_state'), \
             patch.object(ui.LegacyMainWindow, '_check_autostart', return_value=False), \
             patch.object(ui, '_read_full_config', return_value={'assistant_name': 'JARVIS'}):
            self.window = ui.LegacyMainWindow('')
        self.window.hud.hud_style = 'core'
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_text_only_state_cannot_activate_speech(self):
        self.window._apply_state('SPEAKING')
        self.window.hud._step()
        self.assertFalse(self.window.hud.speaking)
        self.assertEqual(self.window.hud._visual_state, 'IDLE')

    def test_product_branding_and_retired_header_and_hud_controls(self):
        self.assertEqual(self.window.windowTitle(), 'JARVIS-DIMO')
        self.assertEqual(self.window._title_lbl.text(), 'JARVIS-DIMO')
        self.assertTrue(self.window._sub_lbl.isHidden())
        self.assertTrue(self.window._connection_lbl.isHidden())
        self.assertFalse(hasattr(self.window, '_hud_btn'))
        self.assertLessEqual(self.window.hud.plasma.width(), 420)

    def test_settings_fit_small_window_and_controls_remain_connected(self):
        self.window.resize(820, 580)
        self.app.processEvents()
        self.window._toggle_drawer(True)
        drawer = self.window._quick_drawer
        self.assertLessEqual(drawer.geometry().bottom(), self.window.centralWidget().height())
        labels = [b.text() for b in drawer.findChildren(QPushButton)]
        for label in ('Audio devices', 'Memory', 'Plugins', 'Models && providers', 'Appearance'):
            self.assertIn(label, labels)
        self.window._toggle_controls(True)
        self.assertFalse(self.window._ctrl_drawer.isHidden())
        self.assertTrue(drawer.isHidden())

    def test_pcm_schedule_activates_and_finishes(self):
        hud = self.window.hud
        hud.push_visemes([(.6, 0., 0.)], .1, time.time() - .01)
        hud._step()
        self.assertTrue(hud.speaking)
        hud._visemes = ([(.6, 0., 0.)], time.time() - 1., .1)
        hud._step()
        self.assertFalse(hud.speaking)
        self.assertEqual(hud._visual_state, 'IDLE')

    def test_hidden_reduces_animation_work(self):
        hud = self.window.hud
        phase = hud.core.phase
        self.window.hide()
        hud._step()
        self.assertEqual(hud._tmr.interval(), 250)
        self.assertEqual(hud.core.phase, phase)

    def test_minimum_size_and_settings_render(self):
        self.window.resize(820, 580)
        self.app.processEvents()
        self.assertGreaterEqual(self.window.hud.width(), 300)
        self.assertFalse(self.window.grab().isNull())
        self.window._open_visual_experience()
        self.app.processEvents()
        self.assertFalse(self.window._visual_dialog.grab().isNull())
        self.window._visual_dialog.close()

    def test_black_surfaces_and_white_text_survive_accent_changes(self):
        old = ui.C.PRI
        try:
            for accent in ('#00d4ff', '#ffbc66', '#aa66ff'):
                ui.apply_ui_accent(accent)
                for key in ('BG', 'PANEL', 'PANEL2', 'DARK'):
                    self.assertEqual(getattr(ui.C, key), '#000000')
                for key in ('TEXT', 'TEXT_DIM', 'TEXT_MED', 'WHITE'):
                    self.assertEqual(getattr(ui.C, key), '#ffffff')
            image = self.window.hud.grab().toImage()
            self.assertEqual(image.pixelColor(0, 0), QColor('#000000'))
            self.assertEqual(self.window._input.palette().color(ui.QPalette.ColorRole.PlaceholderText),
                             QColor('#ffffff'))
        finally:
            ui.apply_ui_accent(old)

    def test_mouse_hover_press_release_and_leave_reach_renderer(self):
        hud = self.window.hud
        cx, cy, radius = hud._core_geometry()
        pos = QPointF(cx + radius * .9, cy)
        def send(kind, button=Qt.MouseButton.NoButton, buttons=Qt.MouseButton.NoButton):
            event = QMouseEvent(kind, pos, pos, button, buttons, Qt.KeyboardModifier.NoModifier)
            self.app.sendEvent(hud, event)
        send(QEvent.Type.MouseMove)
        self.assertTrue(hud.core._pointer_active)
        self.assertAlmostEqual(hud.core._pointer_target[0], .9)
        send(QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
        self.assertTrue(hud.core._pointer_pressed)
        send(QEvent.Type.MouseButtonRelease, Qt.MouseButton.LeftButton)
        self.assertFalse(hud.core._pointer_pressed)
        self.app.sendEvent(hud, QEvent(QEvent.Type.Leave))
        self.assertFalse(hud.core._pointer_active)
        self.assertFalse(hud._core_pressed)
        self.assertFalse(hud.speaking)

    def test_microphone_level_is_used_only_while_fresh_and_unmuted(self):
        hud = self.window.hud
        hud.state = 'LISTENING'
        with patch.object(ui.time, 'monotonic', return_value=100.):
            hud._motion_at = 99.9
            hud.set_audio_level(.8)
            hud._step()
        self.assertEqual(hud._visual_state, 'LISTENING')
        self.assertGreater(hud.core.amplitude, 0.)
        with patch.object(ui.time, 'monotonic', return_value=101.):
            hud._step()
        self.assertEqual(hud._visual_state, 'IDLE')
        hud.muted = True
        with patch.object(ui.time, 'monotonic', return_value=102.):
            hud.set_audio_level(.8)
            hud._step()
        self.assertEqual(hud._visual_state, 'IDLE')


if __name__ == '__main__':
    unittest.main()
