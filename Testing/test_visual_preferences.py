"""Appearance persistence and settings signals; no credentials or runtime calls."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.marklv.memory import config_manager as config


class VisualPreferencesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.file = self.root / "api_keys.json"
        self.file_patch = patch.object(config, "CONFIG_FILE", self.file)
        self.dir_patch = patch.object(config, "CONFIG_DIR", self.root)
        self.file_patch.start()
        self.dir_patch.start()

    def tearDown(self):
        self.file_patch.stop()
        self.dir_patch.stop()
        self.temp.cleanup()

    def test_default_is_plasma_core_and_explicit_face_is_preserved(self):
        self.assertEqual(config.get_hud_style(), "core")
        self.assertEqual(config.get_visual_preferences(), config.VISUAL_DEFAULTS)
        config.save_hud_style("face")
        self.assertEqual(config.get_hud_style(), "face")
        config.save_hud_style("unknown")
        self.assertEqual(config.get_hud_style(), "core")

    def test_round_trip_and_partial_save_preserve_runtime_configuration(self):
        other = {"gemini_api_key": "test-placeholder", "ai_engine": "Ollama",
                 "voice_name": "Charon", "providers": {"mode": "pipeline"},
                 "hud_style": "face", "ui_color": "#cc88ff"}
        self.file.write_text(json.dumps(other), encoding="utf-8")
        preferences = dict(config.VISUAL_DEFAULTS, reactor_style="quantum",
                           speaking_style="wave", energy_intensity=.8,
                           animation_intensity=.3, reduced_motion=True)
        self.assertEqual(config.save_visual_preferences(preferences), preferences)
        self.assertEqual(config.get_visual_preferences(), preferences)
        config.save_visual_preferences(energy_intensity=.2)
        stored = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual({key: stored[key] for key in other}, other)
        self.assertEqual(stored["visual_experience"]["reactor_style"], "quantum")
        self.assertEqual(stored["visual_experience"]["energy_intensity"], .2)

    def test_invalid_and_nonfinite_values_fail_to_defaults(self):
        self.assertEqual(config.normalize_visual_preferences({
            "reactor_style": "unknown", "speaking_style": [],
            "energy_intensity": math.nan, "animation_intensity": math.inf,
            "reduced_motion": "false",
        }), config.VISUAL_DEFAULTS)
        self.assertEqual(config.normalize_visual_preferences([]), config.VISUAL_DEFAULTS)
        self.assertEqual(config.normalize_visual_preferences({"energy_intensity": True})["energy_intensity"], .55)
        self.assertEqual(config.normalize_visual_preferences({"energy_intensity": 100})["energy_intensity"], 1)
        self.assertEqual(config.normalize_visual_preferences({"animation_intensity": -1})["animation_intensity"], 0)

    def test_defaults_are_returned_as_an_independent_copy(self):
        first = config.get_visual_preferences()
        first["reactor_style"] = "arc"
        self.assertEqual(config.get_visual_preferences()["reactor_style"], "plasma")


class VisualPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication
        cls.application = QApplication.instance() or QApplication([])

    def test_panel_initialization_and_refresh_do_not_emit_or_save(self):
        from app.marklv.core.visual_settings import VisualExperiencePanel
        calls = []
        panel = VisualExperiencePanel({}, calls.append)
        panel.set_preferences({"reactor_style": "arc"})
        self.assertEqual(calls, [])
        self.assertEqual(panel._preferences["reactor_style"], "arc")
        panel.deleteLater()

    def test_style_speaking_and_reduced_motion_controls_emit_preferences(self):
        from app.marklv.core.visual_settings import VisualExperiencePanel
        calls = []
        panel = VisualExperiencePanel({}, calls.append)
        panel._previews["quantum"].click()
        self.assertEqual(calls[-1]["reactor_style"], "quantum")
        panel._speaking.setCurrentIndex(1)
        self.assertEqual(calls[-1]["speaking_style"], "wave")
        panel._reduced.setChecked(True)
        self.assertTrue(calls[-1]["reduced_motion"])
        self.assertFalse(panel._sliders["animation_intensity"].isEnabled())
        self.assertEqual(len(calls), 3)
        panel.deleteLater()

    def test_all_production_thumbnails_render_with_theme_changes(self):
        from app.marklv.core.visual_settings import VisualExperiencePanel
        panel = VisualExperiencePanel({}, lambda values: None)
        panel.resize(320, 550)
        panel.show()
        self.application.processEvents()
        for accent in ("#00d4ff", "#b590ee", "#dddddd"):
            panel.set_palette(accent, "#00060a")
            for preview in panel._previews.values():
                image = preview.grab().toImage()
                self.assertFalse(image.isNull())
                self.assertGreater(image.width(), 0)
        panel.close()
        panel.deleteLater()


if __name__ == "__main__":
    unittest.main()
