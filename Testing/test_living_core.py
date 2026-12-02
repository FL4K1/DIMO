"""Deterministic renderer checks; no microphone, playback, model or network."""
import hashlib
import math
import unittest

from PyQt6.QtGui import QColor, QImage, QPainter

from app.marklv.core.living_core import LivingCore


def render(core, size=320, dpr=1.0, color="#00d4ff"):
    image = QImage(round(size * dpr), round(size * dpr), QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(dpr)
    image.fill(QColor("#000000"))
    painter = QPainter(image)
    core.paint(painter, size / 2, size / 2, size * 0.33, QColor(color), QColor("#000000"))
    painter.end()
    return image


class LivingCoreTests(unittest.TestCase):
    def test_three_materials_render_distinct_nonempty_images(self):
        hashes = []
        for style in ("plasma", "arc", "quantum"):
            core = LivingCore()
            core.configure({"reactor_style": style})
            image = render(core)
            empty = image.copy()
            empty.fill(QColor("#000000"))
            self.assertNotEqual(image, empty)
            hashes.append(hashlib.sha256(image.constBits().asstring(image.sizeInBytes())).hexdigest())
        self.assertEqual(len(set(hashes)), 3)

    def test_theme_color_changes_the_rendered_material(self):
        for style in ("plasma", "arc", "quantum"):
            core = LivingCore()
            core.configure({"reactor_style": style})
            cyan = render(core)
            amber = render(core, color="#ffbc66")
            self.assertNotEqual(cyan, amber)

    def test_speaking_uses_input_envelope_and_releases_to_silence(self):
        core = LivingCore()
        core.step(0.016, 1.0, "SPEAKING", True)
        initial = core.amplitude
        self.assertGreater(initial, 0)
        self.assertLess(initial, 1)
        core.step(0.016, 1.0, "SPEAKING", True)
        self.assertGreater(core.amplitude, initial)
        for _ in range(180):
            core.step(1 / 60, 0.0, "IDLE", False)
        self.assertLess(core.amplitude, 0.001)
        self.assertEqual(core.state, "idle")

    def test_text_state_cannot_invent_playback(self):
        core = LivingCore()
        for _ in range(30):
            core.step(1 / 60, 0.9, "SPEAKING", False)
        self.assertFalse(core.speaking)
        self.assertEqual(core.state, "idle")
        self.assertEqual(core.amplitude, 0)

    def test_listening_uses_real_input_and_mute_suppresses_only_input(self):
        core = LivingCore()
        core.step(0.1, 0.5, "LISTENING", False)
        self.assertGreater(core.amplitude, 0)
        core.step(0.1, 1.0, "SPEAKING", True, muted=True)
        self.assertEqual(core.state, "speaking")
        self.assertGreater(core.amplitude, 0.5)
        for _ in range(80):
            core.step(0.1, 1.0, "LISTENING", False, muted=True)
        self.assertEqual(core.state, "idle")
        self.assertLess(core.amplitude, 0.001)

    def test_reduced_motion_stops_geometry_but_preserves_level_feedback(self):
        core = LivingCore()
        core.configure({"reduced_motion": True})
        before = render(core)
        for _ in range(60):
            core.step(1 / 60, 0.7, "SPEAKING", True)
        self.assertEqual(core.phase, 0)
        self.assertGreater(core.amplitude, 0.6)
        self.assertNotEqual(before, render(core))

    def test_resize_and_device_pixel_ratio(self):
        core = LivingCore()
        for size in (80, 320, 640):
            for dpr in (1.0, 1.5, 2.0):
                image = render(core, size, dpr)
                self.assertEqual(image.width(), round(size * dpr))
                self.assertEqual(image.devicePixelRatio(), dpr)
                empty = image.copy()
                empty.fill(QColor("#000000"))
                self.assertNotEqual(image, empty)

    def test_reference_ring_has_empty_center_and_warm_cool_poles(self):
        image = render(LivingCore())
        for x, y in ((160, 160), (140, 140), (180, 180), (0, 0), (319, 319)):
            self.assertEqual(image.pixelColor(x, y), QColor("#000000"))
        top = [image.pixelColor(x, y) for x in range(135, 185) for y in range(40, 70)]
        bottom = [image.pixelColor(x, y) for x in range(135, 185) for y in range(250, 280)]
        self.assertGreater(sum(c.red() for c in top), sum(c.blue() for c in top) * 1.4)
        self.assertGreater(sum(c.blue() for c in bottom), sum(c.red() for c in bottom) * 1.4)

    def test_pointer_deforms_ring_without_inventing_voice(self):
        core = LivingCore()
        control = LivingCore()
        core.set_pointer(.9, .2)
        for _ in range(20):
            core.step(.05, 0., "IDLE", False)
            control.step(.05, 0., "IDLE", False)
        self.assertNotEqual(render(control), render(core))
        self.assertEqual(core.amplitude, 0.)
        self.assertEqual(core.state, "idle")
        self.assertFalse(core.speaking)
        hover_energy = core._pointer_energy
        core.set_pointer(.9, .2, pressed=True)
        for _ in range(20):
            core.step(.05, 0., "IDLE", False)
        self.assertGreater(core._pointer_energy, hover_energy)
        core.set_pointer(0., 0., active=False)
        for _ in range(60):
            core.step(.05, 0., "IDLE", False)
        self.assertLess(core._pointer_energy, .001)
        self.assertLess(abs(core.pointer[0]), .001)

    def test_reduced_motion_suppresses_pointer_geometry(self):
        core = LivingCore()
        core.configure({"reduced_motion": True})
        baseline = render(core)
        core.set_pointer(1., .4, pressed=True)
        for _ in range(20):
            core.step(.05, 0., "IDLE", False)
        self.assertEqual(baseline, render(core))

    def test_pointer_input_is_bounded_and_finite(self):
        core = LivingCore()
        core.set_pointer(1e9, -1e9)
        self.assertEqual(core._pointer_target, (1.8, -1.8))
        for bad in (None, "invalid", float("inf"), float("nan")):
            core.set_pointer(bad, 1., pressed=True)
            core.step(.1, 0., "IDLE", False)
            self.assertFalse(core._pointer_active)
            self.assertFalse(core._pointer_pressed)
            self.assertTrue(all(math.isfinite(v) for v in core.pointer))

    def test_bloom_cache_is_bounded_and_updates_for_theme(self):
        core = LivingCore()
        render(core)
        first = core._bloom
        render(core, size=640, dpr=2.)
        self.assertIs(core._bloom, first)
        self.assertEqual(first.width(), 256)
        render(core, color="#ffbc66")
        self.assertIsNot(core._bloom, first)

    def test_states_and_invalid_values_stay_finite(self):
        core = LivingCore()
        for incoming, expected in (("THINKING", "thinking"), ("Processing locally", "thinking"),
                                   ("LISTENING", "listening"), ("Inference failed", "error"),
                                   ("SLEEPING", "idle")):
            core.step(0.016, float("nan"), incoming, False)
            self.assertEqual(core.state, expected)
            self.assertTrue(math.isfinite(core.amplitude))
        core.configure({"energy_intensity": float("nan"), "animation_intensity": -8,
                        "reactor_style": "unknown"})
        self.assertEqual(core.preferences["reactor_style"], "plasma")
        self.assertEqual(core.preferences["animation_intensity"], 0)


if __name__ == "__main__":
    unittest.main()
