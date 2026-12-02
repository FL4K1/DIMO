import gc
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
MARKLV_DIR = ROOT / "app" / "marklv"
if str(MARKLV_DIR) not in sys.path:
    sys.path.insert(0, str(MARKLV_DIR))

from PyQt6.QtWidgets import QApplication  # noqa: E402
from memory import config_manager  # noqa: E402
from core import spatial_hud  # noqa: E402
import ui  # noqa: E402


class SpatialHudTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["dimo-spatial-hud-test"])
        cls._tmp = tempfile.TemporaryDirectory()
        cls._tmp_dir = Path(cls._tmp.name)
        cls._cfg_file = cls._tmp_dir / "api_keys.json"
        cls._cfg_file.write_text(
            json.dumps({"gemini_api_key": "test-key", "os_system": "Windows"}),
            encoding="utf-8",
        )
        cls._saved_env = {
            k: os.environ.get(k)
            for k in ("TELEGRAM_ENABLED", "TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_USER_ID")
        }

        cls._patches = [
            patch.object(config_manager, "CONFIG_DIR", cls._tmp_dir),
            patch.object(config_manager, "CONFIG_FILE", cls._cfg_file),
            patch.object(spatial_hud, "CONFIG_DIR", cls._tmp_dir),
            patch.object(spatial_hud, "API_FILE", cls._cfg_file),
            patch.object(spatial_hud.SpatialMainWindow, "_check_autostart", return_value=False),
            patch.object(spatial_hud.SpatialMainWindow, "_set_autostart", return_value=False),
        ]
        for p in cls._patches:
            p.start()

        cls.win = ui.MainWindow("", assistant_name="JARVIS")
        cls.win.show()
        cls._wait_until_cls(lambda: cls.win._bridge.js_ready, timeout=12.0)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.win.close()
            cls.win.deleteLater()
            for _ in range(15):
                cls.app.processEvents()
                time.sleep(0.01)
            gc.collect()
        finally:
            for p in reversed(cls._patches):
                p.stop()
            for k, val in cls._saved_env.items():
                if val is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = val
            cls._tmp.cleanup()

    @classmethod
    def _wait_until_cls(cls, pred, timeout: float = 5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            cls.app.processEvents()
            if pred():
                return True
            time.sleep(0.02)
        return False

    def setUp(self):
        self.win.muted = False
        self.win.clear_playback_visuals()
        self.win.on_text_command = None
        self.win.on_interrupt = None
        self.win.on_telegram_config_changed = None

    def _wait_until(self, pred, timeout: float = 5.0):
        return self._wait_until_cls(pred, timeout=timeout)

    def _eval_js(self, expr: str, timeout: float = 3.0):
        box = {"done": False, "val": None}

        def _cb(res):
            box["val"] = res
            box["done"] = True

        self.win.hud_view._page.runJavaScript(expr, _cb)
        self._wait_until(lambda: box["done"], timeout=timeout)
        self.assertTrue(box["done"], f"JS evaluation timed out: {expr}")
        return box["val"]

    def test_01_hud_loads_offline_and_preserves_52461_orb(self):
        hud_dir = spatial_hud.HUD_ASSETS_DIR
        for fname in ("index.html", "hud-bridge.js", "vendor/fonts.css", "vendor/hud.css"):
            txt = (hud_dir / fname).read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r"(?:url\(|src=|href=)\s*[\"']?https?://", txt, re.IGNORECASE),
                f"External CDN URL leaked into offline asset {fname}",
            )

        self._wait_until(lambda: self._eval_js("typeof window.__jarvisOrbDebug === 'function'"), timeout=5.0)
        info = self._eval_js("window.__jarvisOrbDebug()")
        self.assertIsInstance(info, dict)
        # (lonSegments=260 + 1) * (latSegments=200 + 1) = 52,461 particles preserved verbatim from New_ui (2).html
        self.assertEqual(info["particleCount"], 52461)
        self.assertTrue(info["hasRenderer"])
        self.assertAlmostEqual(info["cameraZ"], 4.55, places=2)
        self.assertEqual(info["preset"], "thermal")
        self.assertEqual(self.win.hud_view.console_errors, [])

    def test_02_real_audio_energy_never_fabricates_from_thinking(self):
        self.win.set_state("THINKING")
        self.app.processEvents()
        energy, speaking, playback = self.win._audio_sched.sample(state="THINKING", muted=False)
        self.assertEqual(energy, 0.0)
        self.assertFalse(speaking)
        self.assertFalse(playback)

        self.win.push_playback_level(0.95, 0.6, time.time() - 0.01)
        self.win._tick_audio_energy()
        energy_active, spk_active, is_pb = self.win._audio_sched.sample(state="SPEAKING", muted=False)
        self.assertGreater(energy_active, 0.2)
        self.assertLessEqual(energy_active, 0.55)
        self.assertTrue(spk_active)
        self.assertTrue(is_pb)

        self._wait_until(
            lambda: (self._eval_js("window.__jarvisOrbDebug().uVoiceEnergy") or 0) > 0.04,
            timeout=3.0,
        )
        u_energy = self._eval_js("window.__jarvisOrbDebug().uVoiceEnergy")
        self.assertLessEqual(u_energy, 0.55)
        self.win.clear_playback_visuals()
        e_after, s_after, _ = self.win._audio_sched.sample(state="STANDBY", muted=False)
        self.assertEqual(e_after, 0.0)
        self.assertFalse(s_after)

        # User microphone speech during LISTENING must NEVER drive orb displacement (0.0)
        self.win.set_audio_level(0.8)
        orb_e, orb_spk, orb_pb = self.win._audio_sched.sample(state="LISTENING", muted=False)
        self.assertEqual(orb_e, 0.0)
        self.assertFalse(orb_spk)
        self.assertFalse(orb_pb)

        # Mic UI EQ meter reads RMS cleanly only when unmuted
        self.assertGreater(self.win._audio_sched.sample_mic(state="LISTENING", muted=False), 0.4)
        self.assertEqual(self.win._audio_sched.sample_mic(state="LISTENING", muted=True), 0.0)

    def test_03_command_streaming_abort_mute_and_fullscreen(self):
        commands = []
        ev_cmd = threading.Event()
        interrupts = []

        self.win.on_text_command = lambda txt: (commands.append(txt), ev_cmd.set())
        self.win.on_interrupt = lambda: interrupts.append(True)

        self._eval_js(
            "(() => { "
            "const i = document.getElementById('commandInput'); "
            "i.value = 'Check memory usage'; "
            "document.getElementById('commandForm').dispatchEvent(new Event('submit', {cancelable: true})); "
            "})()"
        )
        self.assertTrue(ev_cmd.wait(3.0))
        self.assertEqual(commands, ["Check memory usage"])

        self.win.stream_token("RAM is at ")
        self.win.stream_token("42%.")
        self._wait_until(
            lambda: "RAM is at 42%." in (self._eval_js("document.getElementById('chatMessages').innerText") or ""),
            timeout=3.0,
        )
        self.win.stream_end("RAM is at 42%.")
        self._wait_until(
            lambda: self._eval_js("document.querySelectorAll('#chatMessages .stream-caret').length") == 0,
            timeout=3.0,
        )

        self._eval_js("document.getElementById('stopResponseBtn').click()")
        self._wait_until(lambda: len(interrupts) == 1, timeout=3.0)
        self.assertEqual(len(interrupts), 1)

        self.assertFalse(self.win.muted)
        self._eval_js("document.getElementById('micToggleBtn').click()")
        self._wait_until(lambda: self.win.muted is True, timeout=3.0)
        lbl = self._eval_js("document.getElementById('micStatusLabel').textContent")
        self.assertIn("muted", lbl.lower())
        self._eval_js("document.getElementById('micToggleBtn').click()")
        self._wait_until(lambda: self.win.muted is False, timeout=3.0)

        self._eval_js("document.getElementById('kbdFullscreenBtn').click()")
        self._wait_until(lambda: self.win.isFullScreen(), timeout=3.0)
        self._eval_js("document.getElementById('kbdFullscreenBtn').click()")
        self._wait_until(lambda: not self.win.isFullScreen(), timeout=3.0)

    def test_04_file_drop_attachment_and_clear(self):
        sample = self._tmp_dir / "notes.txt"
        sample.write_text("Quarterly report draft.", encoding="utf-8")

        received = []
        ev = threading.Event()
        self.win.on_text_command = lambda t: (received.append(t), ev.set())

        self.win._on_file_selected(str(sample))
        self.assertEqual(self.win.current_file, str(sample))
        self.assertTrue(ev.wait(3.0))
        self.assertIn("[FILE_UPLOADED]", received[0])
        self.assertIn("notes.txt", received[0])

        chip_visible = self._wait_until(
            lambda: not self._eval_js("document.getElementById('filePreviewChip').classList.contains('hidden')"),
            timeout=3.0,
        )
        self.assertTrue(chip_visible)
        self._eval_js("document.getElementById('removeFileBtn').click()")
        self._wait_until(lambda: self.win.current_file is None, timeout=3.0)

    def test_05_telemetry_confirm_review_and_quiz(self):
        self._eval_js(
            "window.JarvisBridge.emitLocal('telemetry', "
            "{cpu: 47.4, mem_pct: 61.8, mem_used_gb: 9.8, mem_total_gb: 16, gpu: 33, net_mbps: 2.5, temp: 58})"
        )
        self.app.processEvents()
        self.assertEqual(self._eval_js("document.getElementById('telCpuVal').textContent"), "47%")
        self.assertEqual(self._eval_js("document.getElementById('telMemVal').textContent"), "62%")
        self.assertEqual(self._eval_js("document.getElementById('telTempVal').textContent"), "58°C")

        with patch.object(spatial_hud._confirm_mod, "resolve") as mock_resolve:
            self.win.show_confirm("Restart Service", "Restart local runtime?")
            self._wait_until(
                lambda: not self._eval_js("document.getElementById('securityConfirmBanner').classList.contains('hidden')"),
                timeout=3.0,
            )
            self._eval_js("document.getElementById('confirmAllowBtn').click()")
            self._wait_until(lambda: mock_resolve.called, timeout=3.0)
            mock_resolve.assert_called_with(True)

        self.win.show_review(
            "Contract Review",
            "One clause needs clarification.",
            findings=[{"heading": "Indemnity Cap", "detail": "Unlimited liability.", "severity": "serious", "quote": "Clause 4.2", "suggestion": "Cap at 12 months fees."}],
            unclear=["Governing jurisdiction missing"],
        )
        self._wait_until(
            lambda: not self._eval_js("document.getElementById('contentStageDrawer').classList.contains('hidden')"),
            timeout=3.0,
        )
        review_text = self._eval_js("document.getElementById('contentBody').innerText")
        self.assertIn("Indemnity Cap", review_text)
        self.assertIn("Clause 4.2", review_text)
        self._eval_js("document.getElementById('contentCloseBtn').click()")

        self.win.show_quiz(
            "Math Check",
            [{"question": "What is 6 * 7?", "options": ["36", "42"], "answer": "42", "note": "Basic multiplication"}],
            grade=lambda q, given: str(given).strip() == str(q["answer"]),
        )
        self._wait_until(
            lambda: not self._eval_js("document.getElementById('quizStageCard').classList.contains('hidden')"),
            timeout=3.0,
        )
        self._eval_js(
            "Array.from(document.querySelectorAll('#quizOptionsList button')).find(b => b.textContent === '42').click()"
        )
        self._wait_until(
            lambda: "Correct" in (self._eval_js("document.getElementById('quizFeedbackBox').textContent") or ""),
            timeout=3.0,
        )
        self._eval_js("document.getElementById('quizCloseBtn').click()")

    def test_06_orb_and_telegram_settings_persistence(self):
        self._eval_js("document.querySelector('#presetContainer [data-preset=\"solar\"]').click()")
        self._wait_until(lambda: config_manager.get_orb_preferences().get("preset") == "solar", timeout=3.0)

        reloaded = []
        self.win.on_telegram_config_changed = lambda: reloaded.append(True)
        self._eval_js("document.getElementById('btnSettings').click()")
        self._wait_until(
            lambda: not self._eval_js("document.getElementById('settingsModal').classList.contains('panel-closed')"),
            timeout=3.0,
        )
        self._eval_js(
            "(() => { "
            "document.getElementById('tgEnabledToggle').checked = true; "
            "document.getElementById('tgTokenInput').value = '999888:TEST-TOKEN'; "
            "document.getElementById('tgOwnerIdInput').value = '555444333'; "
            "document.getElementById('saveTelegramBtn').click(); "
            "})()"
        )
        self._wait_until(lambda: len(reloaded) == 1, timeout=3.0)
        tg = config_manager.get_telegram_config()
        self.assertTrue(tg["enabled"])
        self.assertEqual(tg["bot_token"], "999888:TEST-TOKEN")
        self.assertEqual(tg["owner_user_id"], "555444333")
        self._eval_js("document.getElementById('doneSettingsBtn').click()")

    def test_07_jarvis_ui_contract_methods_present(self):
        for attr in (
            "muted", "current_file", "assistant_name", "engine_controller",
            "set_state", "write_log", "stream_token", "stream_end",
            "set_audio_level", "push_visemes", "push_playback_level",
            "clear_playback_visuals", "show_confirm", "hide_confirm",
            "show_content", "show_review", "show_quiz", "hide_quiz",
            "show_camera_frame", "start_camera_stream", "stop_camera_stream",
            "show_video", "stop_video", "set_video_muted", "video_is_playing",
            "notify_phone_connected", "prompt_reconfig", "set_telegram_status",
            "wait_for_api_key", "start_speaking", "stop_speaking", "glance",
        ):
            self.assertTrue(hasattr(spatial_hud.SpatialJarvisUI, attr), f"Missing UI contract member: {attr}")

    def test_08_frameless_titlebar_collapse_dock_dedup_and_newlines(self):
        from PyQt6.QtCore import Qt

        self.assertTrue(bool(self.win.windowFlags() & Qt.WindowType.FramelessWindowHint))
        self.assertTrue((spatial_hud.HUD_ASSETS_DIR / "vendor" / "jarvis_icon.ico").exists())
        self.assertTrue((spatial_hud.HUD_ASSETS_DIR / "vendor" / "jarvis_icon.png").exists())

        self.assertTrue(self._eval_js("Boolean(document.getElementById('customTitlebar'))"))
        self.assertTrue(self._eval_js("Boolean(document.getElementById('closeMobileChatBtn'))"))
        self.assertTrue(
            self._eval_js("document.getElementById('telNetVal').classList.contains('tabular-nums')")
        )

        # User initial matches profile user_name ('Mudit' -> 'M') and duplicate + escaped \n handled
        self._eval_js("window.JarvisBridge.emitLocal('init_state', {user_name: 'Mudit'})")
        self._eval_js("window.JarvisBridge.emitLocal('write_log', {text: 'You: Status please'})")
        self._eval_js("window.JarvisBridge.emitLocal('write_log', {text: 'JARVIS: Stats check.\\\\nEverything is cool.'})")
        self._eval_js("window.JarvisBridge.emitLocal('write_log', {text: 'JARVIS: Stats check.\\\\nEverything is cool.'})")
        self._wait_until(
            lambda: "Everything is cool." in (self._eval_js("document.getElementById('chatMessages').innerText") or ""),
            timeout=3.0,
        )
        html_chat = self._eval_js("document.getElementById('chatMessages').innerHTML")
        self.assertIn("MUDIT", html_chat)
        self.assertNotIn("\\n", self._eval_js("document.getElementById('chatMessages').innerText"))
        self.assertEqual(html_chat.count("Everything is cool."), 1)

        # Collapse Conversation dock cleanly & verify Open Chat pill + expanded header
        self._eval_js("document.getElementById('closeMobileChatBtn').click()")
        self._wait_until(
            lambda: self._eval_js("document.getElementById('conversationDock').classList.contains('dock-collapsed')"),
            timeout=3.0,
        )
        self.assertFalse(
            self._eval_js("document.getElementById('btnMobileChat').classList.contains('lg:hidden')")
        )
        self._eval_js("document.getElementById('btnMobileChat').click()")
        self._wait_until(
            lambda: not self._eval_js("document.getElementById('conversationDock').classList.contains('dock-collapsed')"),
            timeout=3.0,
        )

    def test_09_desktop_icon_setting_venv_shortcut_and_state_stability(self):
        from unittest import mock
        from app.marklv.core import desktop_shortcut

        # 1) Create Desktop Icon option exists in Settings and binds to .venv launcher + root main.py
        self.assertTrue(self._eval_js("Boolean(document.getElementById('createDesktopIconBtn'))"))
        py_exe, launch_script, work_dir = desktop_shortcut.resolve_launcher_targets()
        self.assertIn(".venv", str(py_exe).lower())
        self.assertEqual(launch_script.name, "main.py")
        self.assertTrue(launch_script.exists())
        self.assertTrue(work_dir.exists())

        with mock.patch.object(desktop_shortcut, "get_desktop_dir", return_value=self._tmp_dir):
            self._eval_js("document.getElementById('btnSettings').click()")
            self._wait_until(
                lambda: not self._eval_js("document.getElementById('settingsModal').classList.contains('panel-closed')"),
                timeout=3.0,
            )
            self._eval_js("document.getElementById('createDesktopIconBtn').click()")
            expected_lnk = self._tmp_dir / "J.A.R.V.I.S.lnk"
            self._wait_until(lambda: expected_lnk.exists(), timeout=5.0)
            self._eval_js("document.getElementById('doneSettingsBtn').click()")

        # 2) Verify shader uses monotonic uNoisePhase (no high-freq uTime * energy multiplier)
        vshader = (spatial_hud.HUD_ASSETS_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("uniform float uNoisePhase;", vshader)
        self.assertNotIn("uTime * (0.55 + uVoiceEnergy", vshader)

        # 3) Verify F4 autoRepeat disabled + queued playback/state hysteresis + stable mic label
        self.assertFalse(self.win._mute_shortcut.autoRepeat())
        self.win.clear_playback_visuals()
        self.win.set_state("SPEAKING")
        now = time.time()
        self.win.push_playback_level(0.75, 0.25, now)
        self.win.push_playback_level(0.65, 0.25, now + 0.24)
        self.win._tick_audio_energy()
        self.app.processEvents()
        self.assertEqual(self.win._state, "SPEAKING")

        # Transient LISTENING bounce while speaking hold is active must be ignored
        self.win._apply_state("LISTENING")
        self.assertEqual(self.win._state, "SPEAKING")
        mic_lbl_while_spk = self._eval_js("document.getElementById('micStatusLabel').textContent")
        self.assertEqual(mic_lbl_while_spk, "Microphone enabled")

        # Immediate clear_playback_visuals releases hold cleanly
        self.win.clear_playback_visuals()
        self.assertEqual(self.win._state, "LISTENING")
        self.assertEqual(self._eval_js("document.getElementById('micStatusLabel').textContent"), "Microphone enabled")


if __name__ == "__main__":
    unittest.main()
