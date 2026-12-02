"""Spatial Glassmorphism HUD Host (PyQt6 QWebEngineView + QWebChannel).

Hosts the offline 52,260-particle Three.js + GLSL Spatial HUD
(``app/marklv/assets/hud/index.html``) inside the authoritative Mark-LV
desktop window while preserving 100% of JarvisUI callbacks, real audio
reactivity, hardware telemetry, drag-and-drop file ingestion, dual-stream
video playback, security confirmation gates, and 6-tab settings management.
"""

from __future__ import annotations

import base64
from collections import deque
from dataclasses import dataclass
from io import BytesIO
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Optional

from PyQt6.QtCore import (
    QMetaObject,
    QObject,
    QPointF,
    QSizeF,
    Qt,
    QTimer,
    QUrl,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPalette, QShortcut
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsScene,
    QGraphicsView,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem

    HAVE_VIDEO = True
except Exception:
    HAVE_VIDEO = False
    QAudioOutput = None
    QMediaPlayer = None
    QGraphicsVideoItem = None


try:
    from memory import config_manager
    from memory import memory_manager
    from core import confirm as _confirm_mod
    from core import audio_devices as _audio_dev_mod
    from core import desktop_shortcut as _desktop_shortcut_mod
    from core.engine_manager import APPROVED_LOCAL_TOOLS, LocalModeTransitionController
    from core.ollama_manager import OllamaManager
    from providers import registry as _prov_registry
except ImportError:
    from app.marklv.memory import config_manager
    from app.marklv.memory import memory_manager
    from app.marklv.core import confirm as _confirm_mod
    from app.marklv.core import audio_devices as _audio_dev_mod
    from app.marklv.core import desktop_shortcut as _desktop_shortcut_mod
    from app.marklv.core.engine_manager import (
        APPROVED_LOCAL_TOOLS,
        LocalModeTransitionController,
    )
    from app.marklv.core.ollama_manager import OllamaManager
    from app.marklv.providers import registry as _prov_registry


_BASE_DIR = Path(__file__).resolve().parent.parent
HUD_ASSETS_DIR = (_BASE_DIR / "assets" / "hud").resolve()
CONFIG_DIR = _BASE_DIR / "config"
API_FILE = CONFIG_DIR / "api_keys.json"
_OS = platform.system()

_MIME_AUDIO_HINTS = {".mp3", ".wav", ".ogg", ".flac", ".m4a"}


def _fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def _sanitize_drop_filename(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name or "attachment.bin").name)
    return clean.strip("._") or "attachment.bin"


class _SysTelemetryMonitor:
    """Lightweight background hardware telemetry sampler (real psutil / NVML / WMI)."""

    def __init__(self) -> None:
        self.cpu: float = 0.0
        self.mem: float = 0.0
        self.mem_used_gb: float = 0.0
        self.mem_total_gb: float = 0.0
        self.net: float = 0.0
        self.gpu: float = -1.0
        self.tmp: float = -1.0
        self._lock = threading.Lock()
        self._stop_ev = threading.Event()
        self._slow_tick = 0
        self._pynvml = None
        self._pynvml_h = None
        self._pynvml_ok: Optional[bool] = None

        try:
            import psutil

            self._psutil = psutil
            self._last_net = psutil.net_io_counters()
        except Exception:
            self._psutil = None
            self._last_net = None
        self._last_net_t = time.time()

        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop_ev.is_set():
            try:
                self._sample_once()
            except Exception:
                pass
            if self._stop_ev.wait(1.5):
                break

    def _sample_gpu(self) -> float:
        if self._pynvml_ok is False:
            return -1.0
        try:
            if self._pynvml is None:
                import pynvml

                pynvml.nvmlInit()
                self._pynvml = pynvml
                self._pynvml_h = pynvml.nvmlDeviceGetHandleByIndex(0)
                self._pynvml_ok = True
            util = self._pynvml.nvmlDeviceGetUtilizationRates(self._pynvml_h)
            return float(util.gpu)
        except Exception:
            self._pynvml_ok = False
            return -1.0

    def _sample_temp(self) -> float:
        if self._pynvml_ok and self._pynvml and self._pynvml_h:
            try:
                return float(
                    self._pynvml.nvmlDeviceGetTemperature(
                        self._pynvml_h, self._pynvml.NVML_TEMPERATURE_GPU
                    )
                )
            except Exception:
                pass
        if self._psutil is not None and hasattr(self._psutil, "sensors_temperatures"):
            try:
                temps = self._psutil.sensors_temperatures() or {}
                for entries in temps.values():
                    if entries and getattr(entries[0], "current", None) is not None:
                        return float(entries[0].current)
            except Exception:
                pass
        return -1.0

    def _sample_once(self) -> None:
        if self._psutil is None:
            return
        cpu = float(self._psutil.cpu_percent(interval=None))
        vm = self._psutil.virtual_memory()
        mem = float(vm.percent)
        used_gb = float(vm.used) / (1024**3)
        total_gb = float(vm.total) / (1024**3)

        now = time.time()
        dt = now - self._last_net_t
        nc = self._psutil.net_io_counters()
        net_mb = 0.0
        if dt > 0 and self._last_net is not None and nc is not None:
            delta = (nc.bytes_sent - self._last_net.bytes_sent) + (
                nc.bytes_recv - self._last_net.bytes_recv
            )
            net_mb = max(0.0, float(delta) / dt / (1024 * 1024))
        self._last_net = nc
        self._last_net_t = now

        self._slow_tick = (self._slow_tick + 1) % 3
        gpu = self.gpu
        tmp = self.tmp
        if self._slow_tick == 1:
            gpu = self._sample_gpu()
            tmp = self._sample_temp()

        with self._lock:
            self.cpu = cpu
            self.mem = mem
            self.mem_used_gb = used_gb
            self.mem_total_gb = total_gb
            self.net = net_mb
            self.gpu = gpu
            self.tmp = tmp

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "cpu": round(self.cpu, 1),
                "mem_pct": round(self.mem, 1),
                "mem_used_gb": round(self.mem_used_gb, 2),
                "mem_total_gb": round(self.mem_total_gb, 2),
                "gpu": None if self.gpu < 0 else round(self.gpu, 1),
                "net_mbps": round(self.net, 2),
                "temp": None if self.tmp < 0 else round(self.tmp, 1),
            }

    def stop(self) -> None:
        self._stop_ev.set()
        try:
            if self._thread.is_alive():
                self._thread.join(timeout=0.5)
        except Exception:
            pass


class _AudioReactiveScheduler:
    """Computes real audio envelope from genuine mic RMS and active PCM/viseme schedules.

    Never synthesizes voice energy from text-only processing or generic states.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queue: deque[tuple[list[tuple[float, float, float]], float, float]] = deque(maxlen=64)
        self._smoothed_energy: float = 0.0
        self._last_playback_at: float = 0.0
        self._mic_level: float = 0.0
        self._mic_at: float = 0.0

    def push_visemes(self, frames: list[tuple[float, float, float]], hop: float, at: float) -> None:
        hop_f = max(0.005, float(hop))
        start_f = float(at)
        seg = (list(frames), hop_f, start_f)
        if not seg[0]:
            return
        with self._lock:
            # Trim/drop queued batches strictly behind or overlapping the new cursor so
            # queued future batches never overwrite the currently sounding batch.
            while self._queue and self._queue[-1][2] >= start_f:
                self._queue.pop()
            self._queue.append(seg)

    def push_playback_level(self, level: float, duration: float, at: float) -> None:
        clamped = max(0.0, min(1.0, float(level)))
        self.push_visemes([(clamped, 0.0, 0.0)], max(0.005, float(duration)), at)

    def clear_playback(self) -> None:
        with self._lock:
            self._queue.clear()
            self._smoothed_energy = 0.0
            self._last_playback_at = 0.0

    def set_mic_level(self, level: float, now: Optional[float] = None) -> None:
        with self._lock:
            self._mic_level = max(0.0, min(1.0, float(level)))
            self._mic_at = time.time() if now is None else float(now)

    def sample(
        self,
        *,
        state: str,
        muted: bool,
        now: Optional[float] = None,
    ) -> tuple[float, bool, bool]:
        """Return ``(tts_energy_0_to_1, speaking_active, is_playback)`` strictly from agent TTS playback.

        User microphone input during LISTENING never drives orb displacement (returns 0.0).
        """
        ts = time.time() if now is None else float(now)
        with self._lock:
            while self._queue:
                frames, hop, start_at = self._queue[0]
                end_at = start_at + len(frames) * hop
                if ts > end_at:
                    self._queue.popleft()
                    continue
                if start_at <= ts:
                    idx = min(len(frames) - 1, max(0, int((ts - start_at) / hop)))
                    rms, jaw, _lip = frames[idx]
                    raw = max(0.0, min(0.55, float(rms) * 0.6 + float(jaw) * 0.35))
                    alpha = 0.50 if raw >= self._smoothed_energy else 0.16
                    self._smoothed_energy += (raw - self._smoothed_energy) * alpha
                    self._last_playback_at = ts
                    return (max(0.0, min(0.55, self._smoothed_energy)), True, True)
                # Next batch is queued slightly ahead of wall clock: bridge seamlessly across batches
                if (start_at - ts) <= 0.35 and self._last_playback_at > 0.0 and (ts - self._last_playback_at) < 0.65:
                    self._smoothed_energy *= 0.88
                    return (max(0.02, min(0.55, self._smoothed_energy)), True, True)
                break

            # Brief inter-chunk network pause while runtime state is still SPEAKING
            if (
                str(state or "").upper() == "SPEAKING"
                and self._last_playback_at > 0.0
                and (ts - self._last_playback_at) < 0.35
            ):
                self._smoothed_energy *= 0.85
                return (max(0.02, min(0.55, self._smoothed_energy)), True, True)

            self._smoothed_energy = 0.0
        return (0.0, False, False)

    def sample_mic(self, *, state: str, muted: bool, now: Optional[float] = None) -> float:
        """Return fresh microphone RMS for the mic button equalizer (never for the 3D orb)."""
        ts = time.time() if now is None else float(now)
        with self._lock:
            mic_lvl = self._mic_level
            mic_at = self._mic_at
        is_listening = str(state or "").upper() in {"LISTENING", "PTT", "ACTIVE", "STANDBY"}
        if not muted and is_listening and (ts - mic_at) < 0.35:
            return max(0.0, min(1.0, mic_lvl * 1.25))
        return 0.0


class _LocalHudRequestInterceptor(QWebEngineUrlRequestInterceptor):
    """Permits only bundled local HUD assets, Qt QRC transport, data, and blob URLs."""

    def __init__(self, assets_dir: Path, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._assets_dir = assets_dir.resolve()

    def interceptRequest(self, info) -> None:  # noqa: N802 (Qt override)
        url: QUrl = info.requestUrl()
        scheme = url.scheme().lower()
        if scheme in {"qrc", "data", "blob"}:
            return
        if scheme == "file":
            try:
                local_path = Path(url.toLocalFile()).resolve()
                if local_path == self._assets_dir or self._assets_dir in local_path.parents:
                    return
            except Exception:
                pass
        info.block(True)


class _HudPage(QWebEnginePage):
    """Captures console telemetry/errors and intercepts external clicks safely."""

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.console_messages: deque[tuple[int, str, int, str]] = deque(maxlen=200)
        self.console_errors: list[str] = []
        self.setBackgroundColor(QColor("#030305"))

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID) -> None:  # noqa: N802
        lvl = int(level.value) if hasattr(level, "value") else int(level)
        self.console_messages.append((lvl, str(message), int(lineNumber), str(sourceID)))
        if lvl >= 2:  # Warning / Error
            entry = f"{sourceID}:{lineNumber}: {message}"
            if lvl >= 3:
                self.console_errors.append(entry)
                if len(self.console_errors) > 50:
                    self.console_errors.pop(0)
            print(f"[SpatialHUD JS] {entry}")

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:  # noqa: N802
        scheme = url.scheme().lower()
        if scheme in {"http", "https"}:
            QDesktopServices.openUrl(url)
            return False
        if scheme == "file":
            try:
                local = Path(url.toLocalFile()).resolve()
                if local == HUD_ASSETS_DIR or HUD_ASSETS_DIR in local.parents:
                    return True
            except Exception:
                return False
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)

    def chooseFiles(self, mode, old_files, accepted_mime_types):  # noqa: N802
        path, _ = QFileDialog.getOpenFileName(None, "Attach File for JARVIS", str(Path.home()))
        return [path] if path else []


class SpatialHudView(QWebEngineView):
    """Full-bleed QWebEngineView with native OS drop path extraction & strict CSP."""

    fileDropped = pyqtSignal(str)

    def __init__(self, bridge: "HudBridge", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.bridge = bridge
        self.setAcceptDrops(True)

        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#030305"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#030305"))
        self.setPalette(pal)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        self._page = _HudPage(self)
        self._interceptor = _LocalHudRequestInterceptor(HUD_ASSETS_DIR, self)
        self._page.setUrlRequestInterceptor(self._interceptor)

        settings = self._page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)

        self._channel = QWebChannel(self._page)
        self._channel.registerObject("jarvisBridge", self.bridge)
        self._page.setWebChannel(self._channel)
        self.setPage(self._page)

        index_html = HUD_ASSETS_DIR / "index.html"
        self.load(QUrl.fromLocalFile(str(index_html)))

    @property
    def console_errors(self) -> list[str]:
        return list(self._page.console_errors)

    def cleanup(self) -> None:
        try:
            self.stop()
        except Exception:
            pass
        try:
            self._channel.deregisterObject(self.bridge)
        except Exception:
            pass
        try:
            self._page.setWebChannel(None)
        except Exception:
            pass
        try:
            self._page.setUrlRequestInterceptor(None)
        except Exception:
            pass

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                local = u.toLocalFile()
                if local and Path(local).is_file():
                    event.acceptProposedAction()
                    self.fileDropped.emit(local)
                    return
        super().dropEvent(event)


class HudBridge(QObject):
    """Bidirectional JSON bridge between SpatialMainWindow (Python) and HUD (JS)."""

    hudEvent = pyqtSignal(str)
    _dispatchEventSig = pyqtSignal(str)

    def __init__(self, host: "SpatialMainWindow") -> None:
        super().__init__(host)
        self._host = host
        self._js_ready = False
        self._pending: deque[tuple[str, dict[str, Any]]] = deque(maxlen=250)
        self._dispatchEventSig.connect(self.hudEvent.emit)

    @property
    def js_ready(self) -> bool:
        return self._js_ready

    def emit(self, event_type: str, payload: Optional[dict[str, Any]] = None, *, sticky: bool = True) -> None:
        """Emit an event to the HUD safely from any Python thread."""
        data = dict(payload or {})
        if not self._js_ready:
            if sticky:
                self._pending.append((event_type, data))
            return
        msg = json.dumps({"type": event_type, "payload": data}, ensure_ascii=False)
        self._dispatchEventSig.emit(msg)

    def flush_pending(self) -> None:
        while self._pending:
            ev, payload = self._pending.popleft()
            msg = json.dumps({"type": ev, "payload": payload}, ensure_ascii=False)
            self._dispatchEventSig.emit(msg)

    @pyqtSlot(str, str, result=str)
    def dispatch(self, action: str, payload_json: str) -> str:
        """Handle HUD RPC action and return JSON response string."""
        try:
            payload = json.loads(payload_json) if payload_json else {}
            if not isinstance(payload, dict):
                payload = {}
        except ValueError:
            payload = {}

        try:
            result = self._host._handle_hud_action(action, payload)
            return json.dumps(result if isinstance(result, dict) else {"ok": True, "result": result})
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc)})


class SpatialMainWindow(QMainWindow):
    """Spatial Glassmorphism Desktop HUD hosting QWebEngineView + Mark-LV contracts."""

    _log_sig = pyqtSignal(str)
    _state_sig = pyqtSignal(str)
    _token_sig = pyqtSignal(str)
    _token_end_sig = pyqtSignal(object)
    _confirm_sig = pyqtSignal(str, str)
    _confirm_hide_sig = pyqtSignal()
    _content_sig = pyqtSignal(str, str)
    _review_sig = pyqtSignal(str, str, object, object)
    _quiz_sig = pyqtSignal(str, object, object)
    _quiz_hide_sig = pyqtSignal()
    _cam_frame_sig = pyqtSignal(bytes)
    _cam_stream_sig = pyqtSignal(bool)
    _video_open_sig = pyqtSignal(str, str, bool, str)
    _video_close_sig = pyqtSignal()
    _video_mute_sig = pyqtSignal(bool)
    _phone_sig = pyqtSignal()
    _reconfig_sig = pyqtSignal()
    _tg_status_sig = pyqtSignal(str)

    def __init__(self, face_path: str = "", assistant_name: str = "") -> None:
        super().__init__()
        self._assistant_name = (assistant_name or config_manager.get_assistant_name() or "JARVIS").upper()
        self._muted = False
        self._current_file: Optional[str] = None
        self._state = "STANDBY"
        self._ready = False
        self._clipboard_last = ""
        self._last_own_copy = ""
        self._fullscreen = False
        self._telegram_status = "DISABLED"
        self._last_emitted_energy = -1.0
        self._last_emitted_mic = -1.0
        self._last_emitted_speaking = False
        self._speaking_hold_until = 0.0

        # Assignable Mark-LV runtime callbacks
        self.on_text_command: Optional[Callable[[str], None]] = None
        self.on_remote_clicked: Optional[Callable[[], Any]] = None
        self.on_interrupt: Optional[Callable[[], None]] = None
        self.on_voice_change: Optional[Callable[[], None]] = None
        self.on_engine_change: Optional[Callable[[str], None]] = None
        self.on_audio_device_change: Optional[Callable[[], None]] = None
        self.on_push_to_talk: Optional[Callable[[bool], None]] = None
        self.ptt_hold: Optional[Callable[[bool], None]] = None
        self.get_plugins: Optional[Callable[[], list[dict]]] = None
        self.get_plugin_settings: Optional[Callable[[], list[dict]]] = None
        self.on_wake_toggle: Optional[Callable[[bool], None]] = None
        self.on_wake_manual: Optional[Callable[[], None]] = None
        self.wake_get_state: Optional[Callable[[], dict]] = None
        self.wake_is_ready: Optional[Callable[[], bool]] = None
        self.on_wake_install: Optional[Callable[[], Any]] = None
        self.request_say: Optional[Callable[[str], None]] = None
        self.on_telegram_config_changed: Optional[Callable[[], None]] = None

        # Pending modal decision callbacks
        self._local_confirm_cbs: Optional[tuple[Callable[[], None], Callable[[], None]]] = None
        self._local_fail_cbs: Optional[tuple[Callable[[], None], Callable[[], None]]] = None
        self._quiz_session: Optional[dict[str, Any]] = None

        # Camera & video state
        self._cam_stop = threading.Event()
        self._cam_thread: Optional[threading.Thread] = None
        self._video_on = False
        self._video_split = False
        self._video_auto_muted = False
        self._video_bounds: Optional[tuple[int, int, int, int]] = None

        # Core telemetry & audio engines
        self._metrics = _SysTelemetryMonitor()
        self._audio_sched = _AudioReactiveScheduler()
        self._audio_cache: Optional[dict[str, Any]] = None
        self._audio_warming = False
        self._closing = False

        self.setWindowTitle(f"{self._assistant_name} // Spatial Glassmorphism HUD")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self.resize(1380, 860)
        self.setMinimumSize(960, 620)
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#030305"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#030305"))
        self.setPalette(pal)

        if _OS == "Windows":
            try:
                import ctypes

                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "jarvis.dimo.spatial.hud"
                )
            except Exception:
                pass

        ico_hud = HUD_ASSETS_DIR / "vendor" / "jarvis_icon.ico"
        ico = ico_hud if ico_hud.exists() else (CONFIG_DIR / "jarvis.ico")
        if ico.exists():
            icon_obj = QIcon(str(ico))
            self.setWindowIcon(icon_obj)
            qt_app = QApplication.instance()
            if qt_app is not None:
                qt_app.setWindowIcon(icon_obj)

        # Host root + WebView
        self._bridge = HudBridge(self)
        self.hud_view = SpatialHudView(self._bridge, self)
        self.hud_view.fileDropped.connect(self._on_file_selected)
        self.setCentralWidget(self.hud_view)

        # Floating child native video surface (positioned over #videoStageSurface)
        self._init_video_surface()

        # Engine Transition Controller (Local LLM vs Gemini Live)
        self.engine_controller = LocalModeTransitionController(
            active_engine=config_manager.get_ai_engine(),
            ollama_manager=OllamaManager(model=config_manager.get_llm_model()),
            save_engine_fn=config_manager.save_ai_engine,
            show_confirm_dialog_fn=self._show_local_confirm,
            show_failure_dialog_fn=self._show_local_failure,
            notify_progress_fn=self._on_engine_progress,
            on_mode_changed_fn=self._on_engine_mode_changed,
        )
        self._engine_controller = self.engine_controller

        # Wire Qt cross-thread signals
        self._wire_signals()
        self._bind_shortcuts()

        # Bind security confirmation gate
        try:
            _confirm_mod.bind(self.show_confirm, self.hide_confirm, self.write_log)
        except Exception:
            pass

        # Timers: 30Hz genuine audio reactivity + 1.2s hardware telemetry + clipboard watch
        self._audio_tmr = QTimer(self)
        self._audio_tmr.timeout.connect(self._tick_audio_energy)
        self._audio_tmr.start(33)

        self._tel_tmr = QTimer(self)
        self._tel_tmr.timeout.connect(self._push_telemetry)
        self._tel_tmr.start(1200)

        self._clip_tmr = QTimer(self)
        self._clip_tmr.timeout.connect(self._poll_clipboard)
        self._clip_tmr.start(1500)

        # Startup readiness
        if self._check_config():
            self._ready = True
        else:
            self._bridge.emit("show_setup", {"os": _OS})
        self._warm_wake_state()

    def _wire_signals(self) -> None:
        self._log_sig.connect(lambda t: self._bridge.emit("write_log", {"text": t}))
        self._state_sig.connect(self._apply_state)
        self._token_sig.connect(lambda d: self._bridge.emit("stream_token", {"delta": d}))
        self._token_end_sig.connect(lambda txt: self._bridge.emit("stream_end", {"text": txt}))
        self._confirm_sig.connect(
            lambda title, detail: self._bridge.emit("show_confirm", {"title": title, "detail": detail})
        )
        self._confirm_hide_sig.connect(lambda: self._bridge.emit("hide_confirm", {}))
        self._content_sig.connect(
            lambda t, body: self._bridge.emit("show_content", {"title": t, "text": body})
        )
        self._review_sig.connect(self._emit_review)
        self._quiz_sig.connect(self._show_quiz_slot)
        self._quiz_hide_sig.connect(self._hide_quiz_slot)
        self._cam_frame_sig.connect(self._show_camera_frame_slot)
        self._cam_stream_sig.connect(self._on_cam_stream_state)
        self._video_open_sig.connect(self._on_video_open)
        self._video_close_sig.connect(self._on_video_close)
        self._video_mute_sig.connect(self._set_video_muted)
        self._phone_sig.connect(lambda: self._bridge.emit("phone_connected", {}))
        self._reconfig_sig.connect(lambda: self._bridge.emit("show_setup", {"os": _OS}))
        self._tg_status_sig.connect(self._on_tg_status_slot)

    def _bind_shortcuts(self) -> None:
        self._mute_shortcut = QShortcut(QKeySequence("F4"), self)
        self._mute_shortcut.setAutoRepeat(False)
        self._mute_shortcut.activated.connect(self._toggle_mute)

        self._fullscreen_shortcut = QShortcut(QKeySequence("F11"), self)
        self._fullscreen_shortcut.setAutoRepeat(False)
        self._fullscreen_shortcut.activated.connect(self._toggle_fullscreen)

        self._ptt_shortcut = QShortcut(QKeySequence("Ctrl+Space"), self)
        self._ptt_shortcut.setAutoRepeat(False)
        self._ptt_shortcut.activated.connect(self._toggle_ptt_shortcut)
        self._ptt_active = False

    def _init_video_surface(self) -> None:
        self._video_cont = QWidget(self)
        self._video_cont.setStyleSheet("background: #05060a; border-radius: 10px;")
        self._video_cont.hide()
        self._video_lay = QVBoxLayout(self._video_cont)
        self._video_lay.setContentsMargins(0, 0, 0, 0)

        self._video_player = None
        self._video_audio = None
        self._video_sound = None
        self._video_sound_out = None
        self._video_scene = None
        self._video_item = None
        self._video_view = None
        self._video_sync = None

    def _ensure_video_players(self) -> bool:
        if not HAVE_VIDEO:
            return False
        if self._video_player is not None:
            return True

        self._video_scene = QGraphicsScene(self._video_cont)
        self._video_view = QGraphicsView(self._video_scene, self._video_cont)
        self._video_view.setStyleSheet("background: #05060a; border: none;")
        self._video_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._video_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._video_lay.addWidget(self._video_view)

        self._video_item = QGraphicsVideoItem()
        self._video_scene.addItem(self._video_item)

        self._video_player = QMediaPlayer(self)
        self._video_audio = QAudioOutput(self)
        self._video_player.setAudioOutput(self._video_audio)
        self._video_player.setVideoOutput(self._video_item)
        self._video_item.nativeSizeChanged.connect(self._fit_video)

        self._video_sound = QMediaPlayer(self)
        self._video_sound_out = QAudioOutput(self)
        self._video_sound.setAudioOutput(self._video_sound_out)

        self._video_sync = QTimer(self)
        self._video_sync.setInterval(400)
        self._video_sync.timeout.connect(self._sync_video_sound)
        return True

    # ── JarvisUI / MainWindow Properties & Public Interface ─────────────────

    @property
    def muted(self) -> bool:
        return self._muted

    @muted.setter
    def muted(self, val: bool) -> None:
        self._set_muted(bool(val), note=None)

    @property
    def current_file(self) -> Optional[str]:
        return self._current_file

    def _check_config(self) -> bool:
        if not API_FILE.exists():
            return False
        try:
            data = json.loads(API_FILE.read_text(encoding="utf-8"))
            if data.get("gemini_api_key") and data.get("os_system"):
                return True
            return bool(data.get("ai_engine") == "local_llm" and data.get("os_system"))
        except Exception:
            return False

    def _warm_wake_state(self) -> None:
        self._bridge.emit("wake_state", self._build_wake_payload())

    def _build_wake_payload(self) -> dict[str, Any]:
        installed = bool(self.wake_is_ready()) if self.wake_is_ready else False
        st = self.wake_get_state() if self.wake_get_state else {"enabled": False, "awake": False, "ready": installed}
        return {
            "installed": installed,
            "enabled": bool(st.get("enabled")),
            "awake": bool(st.get("awake")),
            "ready": bool(st.get("ready", installed)),
        }

    def _build_init_payload(self) -> dict[str, Any]:
        eng = config_manager.get_ai_engine()
        model = config_manager.get_llm_model()
        hdr = f"LOCAL · {model}" if eng == "local_llm" else "GEMINI LIVE"
        return {
            "orb": config_manager.get_orb_preferences(),
            "state": self._state,
            "muted": self._muted,
            "wake": self._build_wake_payload(),
            "header_mode": hdr,
            "user_name": config_manager.get_user_name() or "User",
            "assistant_name": self._assistant_name,
            "maximized": self.isMaximized(),
            "telemetry": self._metrics.snapshot(),
        }

    # ── State & Audio Reactive Loop ─────────────────────────────────────────

    def set_state(self, state: str) -> None:
        self._state_sig.emit(str(state or "STANDBY"))

    def _apply_state(self, state: str) -> None:
        norm = str(state or "STANDBY").strip().upper().replace(" ", "_")
        now = time.monotonic()
        # Hysteresis: ignore transient SPEAKING -> LISTENING reverts while TTS playback hold is active
        if self._state == "SPEAKING" and norm == "LISTENING" and now < self._speaking_hold_until:
            return
        if norm == "SPEAKING":
            self._speaking_hold_until = max(self._speaking_hold_until, now + 0.55)
        elif norm in {"STANDBY", "SLEEPING", "THINKING", "OFFLINE"}:
            self._speaking_hold_until = 0.0
        if norm == self._state:
            return
        self._state = norm
        self._bridge.emit("state_change", {"state": norm})

    def set_audio_level(self, level: float) -> None:
        self._audio_sched.set_mic_level(level)

    def push_visemes(self, frames, hop: float, at: float) -> None:
        self._audio_sched.push_visemes(frames, hop, at)

    def push_playback_level(self, level: float, duration: float, at: float) -> None:
        self._audio_sched.push_playback_level(level, duration, at)

    def clear_playback_visuals(self) -> None:
        self._speaking_hold_until = 0.0
        self._audio_sched.clear_playback()
        self._last_emitted_energy = 0.0
        self._last_emitted_speaking = False
        self._bridge.emit("voice_energy", {"level": 0.0, "speaking": False, "playback": False}, sticky=False)
        if self._state == "SPEAKING":
            self._apply_state("LISTENING" if not self._muted else "STANDBY")

    def _tick_audio_energy(self) -> None:
        now = time.monotonic()
        energy, speaking, is_playback = self._audio_sched.sample(
            state=self._state,
            muted=self._muted,
        )
        mic_level = self._audio_sched.sample_mic(state=self._state, muted=self._muted)
        if speaking:
            self._speaking_hold_until = now + 0.55
            if self._state != "SPEAKING":
                self._apply_state("SPEAKING")
            self._last_emitted_speaking = True
        elif self._state == "SPEAKING" and now >= self._speaking_hold_until:
            self._last_emitted_speaking = False
            self._apply_state("LISTENING" if not self._muted else "STANDBY")
        else:
            self._last_emitted_speaking = speaking

        energy_changed = abs(energy - self._last_emitted_energy) > 0.015 or (
            energy == 0.0 and self._last_emitted_energy > 0.0
        )
        mic_changed = abs(mic_level - self._last_emitted_mic) > 0.04 or (
            mic_level == 0.0 and self._last_emitted_mic > 0.0
        )
        if energy_changed or mic_changed:
            self._last_emitted_energy = energy
            self._last_emitted_mic = mic_level
            self._bridge.emit(
                "voice_energy",
                {
                    "level": round(energy, 4),
                    "mic_level": round(mic_level, 4),
                    "speaking": speaking,
                    "playback": is_playback,
                },
                sticky=False,
            )

    def _push_telemetry(self) -> None:
        self._bridge.emit("telemetry", self._metrics.snapshot(), sticky=False)

    # ── Logging & Streaming ─────────────────────────────────────────────────

    def write_log(self, text: str) -> None:
        self._log_sig.emit(str(text))

    def stream_token(self, delta: str) -> None:
        if delta:
            self._token_sig.emit(str(delta))

    def stream_end(self, final_text: Optional[str] = None) -> None:
        self._token_end_sig.emit(final_text)

    # ── Mute, Interrupt, Fullscreen & PTT ───────────────────────────────────

    def _set_muted(self, muted: bool, note: Optional[str] = None) -> None:
        new_muted = bool(muted)
        if new_muted == self._muted and note is None:
            return
        self._muted = new_muted
        self._bridge.emit("mute_state", {"muted": self._muted})
        if self._muted:
            self._speaking_hold_until = 0.0
            self._apply_state("STANDBY")
        elif self._state != "SPEAKING":
            self._apply_state("LISTENING")
        if note:
            self.write_log(f"SYS: {note}")

    def _toggle_mute(self) -> None:
        self._video_auto_muted = False
        self._set_muted(
            not self._muted,
            "Microphone muted (F4)." if not self._muted else "Microphone unmuted (F4).",
        )

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
            self._fullscreen = False
        else:
            self.showFullScreen()
            self._fullscreen = True
        self._bridge.emit(
            "window_state",
            {"maximized": self.isMaximized(), "fullscreen": self._fullscreen},
        )

    def _on_escape_key(self) -> None:
        self._bridge.emit("hide_confirm", {})
        try:
            _confirm_mod.resolve(False)
        except Exception:
            pass
        if self.on_interrupt:
            self.on_interrupt()

    def _toggle_ptt_shortcut(self) -> None:
        if callable(self.ptt_hold):
            self._ptt_active = not self._ptt_active
            self.ptt_hold(self._ptt_active)
            self._apply_state("LISTENING" if self._ptt_active else "STANDBY")

    # ── Files & Clipboard ───────────────────────────────────────────────────

    def _on_file_selected(self, path: str) -> None:
        self._current_file = path
        p = Path(path)
        size = _fmt_size(p.stat().st_size) if p.exists() else "0 B"
        self._bridge.emit(
            "file_attached",
            {"path": str(path), "name": p.name, "sizeBytes": p.stat().st_size if p.exists() else 0},
        )
        self.write_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            msg = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the file '{p.name}' "
                f"({size}) has been uploaded and ask what they'd like to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def _ingest_dropped_file(self, name: str, data_url: str) -> Optional[str]:
        if "," not in data_url:
            return None
        b64 = data_url.split(",", 1)[1]
        raw = base64.b64decode(b64)
        staging_dir = Path(tempfile.gettempdir()) / "dimo_hud_drops"
        staging_dir.mkdir(parents=True, exist_ok=True)
        dest = staging_dir / f"{int(time.time())}_{_sanitize_drop_filename(name)}"
        dest.write_bytes(raw)
        self._on_file_selected(str(dest))
        return str(dest)

    def _poll_clipboard(self) -> None:
        cb = QApplication.clipboard()
        if not cb:
            return
        txt = cb.text() or ""
        if len(txt.strip()) <= 4 or txt == self._clipboard_last or txt == self._last_own_copy:
            return
        self._clipboard_last = txt
        self._bridge.emit("clipboard_update", {"text": txt[:2000]}, sticky=False)

    # ── Security Confirm Gate & Local Mode Dialogs ──────────────────────────

    def show_confirm(self, title: str, detail: str) -> None:
        self._confirm_sig.emit(str(title or ""), str(detail or ""))

    def hide_confirm(self) -> None:
        self._confirm_hide_sig.emit()

    def _show_local_confirm(self, on_continue: Callable[[], None], on_cancel: Callable[[], None]) -> None:
        self._local_confirm_cbs = (on_continue, on_cancel)
        self._bridge.emit("show_local_confirm", {"tools": sorted(APPROVED_LOCAL_TOOLS)})

    def _show_local_failure(
        self, title: str, detail: str, on_retry: Callable[[], None], on_stay_online: Callable[[], None]
    ) -> None:
        self._local_fail_cbs = (on_retry, on_stay_online)
        self._bridge.emit("show_local_failure", {"title": title, "detail": detail})

    def _on_engine_progress(self, status_text: str, detail: str = "") -> None:
        self._apply_state("THINKING")
        if status_text or detail:
            self.write_log(f"SYS: {status_text} {detail}".strip())

    def _on_engine_mode_changed(self, mode: str) -> None:
        model = config_manager.get_llm_model()
        hdr = f"LOCAL · {model}" if mode == "local_llm" else "NEURAL LINK · GEMINI LIVE"
        self._bridge.emit("header_mode", {"text": hdr})
        if callable(self.on_engine_change):
            self.on_engine_change(mode)

    # ── Content / Review / Quiz / Camera / Video Overlays ──────────────────

    def show_content(self, title: str, text: str) -> None:
        self._content_sig.emit(str(title or ""), str(text or ""))

    def show_review(self, title: str, summary: str, findings, unclear=None) -> None:
        self._review_sig.emit(str(title or ""), str(summary or ""), findings or [], unclear or [])

    def _emit_review(self, title: str, summary: str, findings, unclear) -> None:
        self._bridge.emit(
            "show_review",
            {"title": title, "summary": summary, "findings": list(findings), "unclear": list(unclear)},
        )

    def show_quiz(self, topic: str, questions, grade=None) -> None:
        self._quiz_sig.emit(str(topic or ""), list(questions or []), grade)

    def hide_quiz(self) -> None:
        self._quiz_hide_sig.emit()

    def _show_quiz_slot(self, topic: str, questions, grader) -> None:
        if not questions:
            return
        self._quiz_session = {
            "topic": topic,
            "questions": list(questions),
            "grader": grader,
            "results": [],
        }
        self._bridge.emit("show_quiz", {"topic": topic, "questions": list(questions)})

    def _hide_quiz_slot(self) -> None:
        self._quiz_session = None
        self._bridge.emit("hide_quiz", {})

    def _grade_quiz_answer(self, idx: int, given: str) -> dict[str, Any]:
        sess = self._quiz_session
        if not sess or not (0 <= idx < len(sess["questions"])):
            return {"verdict": None}
        q = sess["questions"][idx]
        grader = sess.get("grader")
        verdict = None
        if callable(grader):
            try:
                verdict = grader(q, given)
            except Exception:
                verdict = None
        sess["results"].append(
            {
                "question": q.get("question", ""),
                "given": given,
                "answer": q.get("answer", ""),
                "correct": verdict,
            }
        )
        return {
            "verdict": verdict,
            "answer": q.get("answer", ""),
            "note": q.get("note", ""),
        }

    def _finish_quiz_session(self) -> dict[str, Any]:
        sess = self._quiz_session
        if not sess:
            return {"summary": "Quiz closed."}
        results = sess["results"]
        right = sum(1 for r in results if r["correct"] is True)
        unsure = sum(1 for r in results if r["correct"] is None)
        total = len(sess["questions"])
        summary = f"Score: {right}/{total} correct" + (f" ({unsure} open-ended)" if unsure else "")
        self.write_log(f"QUIZ [{sess['topic']}]: {summary}")
        if callable(self.request_say) and results:
            self.request_say(
                f"The quiz on {sess['topic']} finished with {summary}. "
                f"Briefly congratulate or review missed items."
            )
        self._quiz_session = None
        return {"summary": summary}

    def show_camera_frame(self, img_bytes: bytes) -> None:
        self._cam_frame_sig.emit(bytes(img_bytes))

    def _show_camera_frame_slot(self, img_bytes: bytes) -> None:
        b64 = base64.b64encode(img_bytes).decode("ascii")
        self._bridge.emit("camera_frame", {"dataUrl": f"data:image/jpeg;base64,{b64}"}, sticky=False)

    def start_camera_stream(self) -> None:
        if self._cam_thread and self._cam_thread.is_alive():
            return
        self._cam_stop.clear()
        self._cam_thread = threading.Thread(target=self._cam_loop, daemon=True)
        self._cam_thread.start()

    def stop_camera_stream(self) -> None:
        self._cam_stop.set()
        self._bridge.emit("camera_closed", {}, sticky=False)

    def _on_cam_stream_state(self, active: bool) -> None:
        if not active:
            self._bridge.emit("camera_closed", {}, sticky=False)

    def _cam_loop(self) -> None:
        try:
            import cv2

            cam_idx = 0
            try:
                cfg = json.loads(API_FILE.read_text(encoding="utf-8"))
                cam_idx = int(cfg.get("camera_index", 0))
            except Exception:
                pass
            backend = cv2.CAP_DSHOW if _OS == "Windows" else getattr(cv2, "CAP_ANY", 0)
            cap = cv2.VideoCapture(cam_idx, backend)
            if not cap.isOpened():
                cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                return
            for _ in range(5):
                cap.read()
            while not self._cam_stop.wait(0.033) and cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                    if ok:
                        self._cam_frame_sig.emit(buf.tobytes())
            cap.release()
        except Exception as exc:
            print(f"[SpatialHUD Camera] Error: {exc}")
        finally:
            self._cam_stream_sig.emit(False)

    # ── Dual-Stream Video Playback Overlay ──────────────────────────────────

    def show_video(self, source: str, title: str = "", muted: bool = True, audio_source: str = "") -> None:
        self._video_open_sig.emit(str(source), str(title), bool(muted), str(audio_source or ""))

    def stop_video(self) -> None:
        self._video_close_sig.emit()

    def set_video_muted(self, muted: bool) -> None:
        self._video_mute_sig.emit(bool(muted))

    def video_is_playing(self) -> bool:
        return bool(self._video_on)

    def _on_video_open(self, source: str, title: str, muted: bool, audio_source: str = "") -> None:
        if not self._ensure_video_players():
            self.write_log("SYS: Video playback requires PyQt6-Multimedia.")
            return
        self._cam_stop.set()
        self._video_split = bool(audio_source)
        is_url = source.startswith(("http://", "https://", "file://"))
        try:
            is_local = (not is_url) and Path(source).exists()
        except OSError:
            is_local = False
        url = QUrl.fromLocalFile(source) if is_local else QUrl(source)
        self._video_player.setSource(url)
        if self._video_split and self._video_sound:
            self._video_sound.setSource(QUrl(audio_source))
        self._video_on = True
        self._set_video_muted(muted)
        self._video_cont.show()
        self._video_cont.raise_()
        if self._video_bounds:
            self._video_cont.setGeometry(*self._video_bounds)
        else:
            self._video_cont.setGeometry(28, 128, 416, 234)
        self._video_player.play()
        if self._video_split and self._video_sound:
            self._video_sound.play()
            if self._video_sync:
                self._video_sync.start()
        self._bridge.emit("video_state", {"playing": True, "title": title or "Media", "muted": muted})

    def _on_video_close(self) -> None:
        if self._video_sync:
            self._video_sync.stop()
        for player in (self._video_player, self._video_sound):
            if player:
                player.stop()
                player.setSource(QUrl())
        self._video_cont.hide()
        self._video_on = False
        self._video_split = False
        self._sync_mic_for_video()
        self._bridge.emit("video_state", {"playing": False, "title": "", "muted": True})

    def _set_video_muted(self, muted: bool) -> None:
        m = bool(muted)
        if self._video_audio:
            self._video_audio.setMuted(m)
        if self._video_sound_out:
            self._video_sound_out.setMuted(m)
        self._sync_mic_for_video()
        self._bridge.emit("video_state", {"playing": self._video_on, "muted": m})

    def _sync_mic_for_video(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        sound_on = bool(self._video_on and out and not out.isMuted())
        if sound_on and not self._muted:
            self._video_auto_muted = True
            self._set_muted(True, "Video sound is on — mic muted automatically until silent.")
        elif not sound_on and self._video_auto_muted:
            self._video_auto_muted = False
            self._set_muted(False, "Video quiet — microphone restored.")

    def _sync_video_sound(self) -> None:
        if not (self._video_split and self._video_sound and self._video_player):
            return
        try:
            if self._video_player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                return
            drift = self._video_sound.position() - self._video_player.position()
            if abs(drift) > 300:
                self._video_sound.setPosition(self._video_player.position())
        except Exception:
            pass

    def _fit_video(self, *_a) -> None:
        if not (self._video_item and self._video_view and self._video_scene):
            return
        native = self._video_item.nativeSize()
        if native.isEmpty():
            return
        view_sz = self._video_view.viewport().size()
        if view_sz.width() <= 0 or view_sz.height() <= 0:
            return
        scale = min(view_sz.width() / native.width(), view_sz.height() / native.height())
        w, h = native.width() * scale, native.height() * scale
        self._video_item.setSize(QSizeF(w, h))
        self._video_scene.setSceneRect(0, 0, w, h)
        self._video_view.centerOn(self._video_item)

    # ── Settings, Providers, Audio, Memory, Plugins & Remote RPC ────────────

    def _warm_audio_cache(self, refresh: bool = False) -> None:
        if (self._audio_warming and not refresh) or self._closing:
            return
        self._audio_warming = True

        def _worker() -> None:
            com_init = False
            try:
                if _OS == "Windows":
                    try:
                        import ctypes

                        ctypes.windll.ole32.CoInitialize(None)
                        com_init = True
                    except Exception:
                        pass
                if self._closing:
                    return
                inputs = [{"name": n, "index": n} for n in _audio_dev_mod.list_devices("input", refresh=refresh)]
                if self._closing:
                    return
                outputs = [{"name": n, "index": n} for n in _audio_dev_mod.list_devices("output", refresh=refresh)]
                sel_out = config_manager.get_output_device()
                vol = _audio_dev_mod.get_output_volume(sel_out)
                snap = {
                    "inputs": inputs,
                    "outputs": outputs,
                    "selected_input": config_manager.get_input_device(),
                    "selected_output": sel_out,
                    "output_volume": 0.8 if vol is None else max(0.0, min(1.0, float(vol) / 100.0)),
                }
                self._audio_cache = snap
                if not self._closing:
                    self._bridge.emit("audio_devices", {"audio": snap}, sticky=False)
            except Exception:
                pass
            finally:
                if com_init:
                    try:
                        import ctypes

                        ctypes.windll.ole32.CoUninitialize()
                    except Exception:
                        pass
                self._audio_warming = False

        self._audio_thread = threading.Thread(target=_worker, daemon=True)
        self._audio_thread.start()

    def _build_audio_snapshot(self, refresh: bool = False) -> dict[str, Any]:
        if refresh or self._audio_cache is None:
            self._warm_audio_cache(refresh=refresh)
        if self._audio_cache is not None:
            return dict(self._audio_cache)
        return {
            "inputs": [],
            "outputs": [],
            "selected_input": config_manager.get_input_device(),
            "selected_output": config_manager.get_output_device(),
            "output_volume": 0.8,
        }

    def _build_providers_snapshot(self) -> list[dict[str, Any]]:
        pipeline = config_manager.get_pipeline()
        out = []
        for meta in _prov_registry.discover():
            pid = meta.get("id", "")
            role = meta.get("role", "")
            cfg = config_manager.get_provider_config(pid)
            out.append(
                {
                    "id": pid,
                    "name": meta.get("name", pid),
                    "role": role,
                    "description": meta.get("description", ""),
                    "fields": meta.get("fields", []),
                    "config": cfg,
                    "active": pipeline.get(role) == pid,
                    "missing": _prov_registry.missing_fields(pid, cfg),
                }
            )
        return out

    def _check_autostart(self) -> bool:
        try:
            if _OS == "Windows":
                import winreg

                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run",
                    0,
                    winreg.KEY_READ,
                )
                try:
                    winreg.QueryValueEx(key, "JARVIS_AI")
                    return True
                except FileNotFoundError:
                    return False
                finally:
                    winreg.CloseKey(key)
            if _OS == "Darwin":
                return (Path.home() / "Library" / "LaunchAgents" / "com.jarvis.assistant.plist").exists()
            return (Path.home() / ".config" / "autostart" / "jarvis.desktop").exists()
        except Exception:
            return False

    def _set_autostart(self, desired: bool) -> bool:
        current = self._check_autostart()
        if bool(desired) == current:
            return current
        script = str(_BASE_DIR / "main.py")
        try:
            if _OS == "Windows":
                import winreg

                reg = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run",
                    0,
                    winreg.KEY_ALL_ACCESS,
                )
                try:
                    if not desired:
                        winreg.DeleteValue(reg, "JARVIS_AI")
                    else:
                        pythonw = Path(sys.executable).parent / "pythonw.exe"
                        exe = str(pythonw if pythonw.exists() else sys.executable)
                        winreg.SetValueEx(reg, "JARVIS_AI", 0, winreg.REG_SZ, f'"{exe}" "{script}"')
                finally:
                    winreg.CloseKey(reg)
            elif _OS == "Darwin":
                plist = Path.home() / "Library" / "LaunchAgents" / "com.jarvis.assistant.plist"
                plist.parent.mkdir(parents=True, exist_ok=True)
                if not desired:
                    plist.unlink(missing_ok=True)
                else:
                    plist.write_text(
                        '<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                        '<plist version="1.0"><dict>\n'
                        '  <key>Label</key><string>com.jarvis.assistant</string>\n'
                        f'  <key>ProgramArguments</key><array><string>{sys.executable}</string><string>{script}</string></array>\n'
                        '  <key>RunAtLoad</key><true/>\n'
                        '</dict></plist>\n',
                        encoding="utf-8",
                    )
            else:
                desk = Path.home() / ".config" / "autostart" / "jarvis.desktop"
                desk.parent.mkdir(parents=True, exist_ok=True)
                if not desired:
                    desk.unlink(missing_ok=True)
                else:
                    desk.write_text(
                        f"[Desktop Entry]\nName={self._assistant_name}\n"
                        f"Exec={sys.executable} {script}\n"
                        "Type=Application\nTerminal=false\nX-GNOME-Autostart-enabled=true\n",
                        encoding="utf-8",
                    )
            self.write_log(f"SYS: Auto-start {'enabled' if desired else 'disabled'}.")
            return bool(desired)
        except Exception as exc:
            self.write_log(f"ERR: Auto-start failed — {exc}")
            return current

    def _build_full_settings(self) -> dict[str, Any]:
        tg = config_manager.get_telegram_config()
        tg["status"] = self._telegram_status
        return {
            "gemini_api_key": config_manager.get_gemini_key() or "",
            "ai_engine": config_manager.get_ai_engine(),
            "llm_model": config_manager.get_llm_model(),
            "voice": config_manager.get_voice(),
            "available_voices": list(getattr(config_manager, "AVAILABLE_VOICES", ["Kore", "Puck", "Charon", "Aoede", "Fenrir"])),
            "media_resolution": config_manager.get_media_resolution(),
            "thinking_enabled": config_manager.get_thinking_enabled(),
            "proactive_audio": config_manager.get_proactive_audio_enabled(),
            "brief_enabled": config_manager.get_brief_enabled(),
            "push_to_talk": config_manager.get_push_to_talk_enabled(),
            "autostart": self._check_autostart(),
            "turn_tuning": config_manager.get_turn_tuning(),
            "orb": config_manager.get_orb_preferences(),
            "wake": self._build_wake_payload(),
            "provider_mode": config_manager.get_provider_mode(),
            "sidecar_provider": config_manager.get_sidecar_provider(),
            "sidecar_first": config_manager.get_sidecar_first(),
            "providers": self._build_providers_snapshot(),
            "audio": self._build_audio_snapshot(),
            "memory": memory_manager.all_entries_for_ui(),
            "plugins": self.get_plugins() if self.get_plugins else [],
            "plugin_schemas": self.get_plugin_settings() if self.get_plugin_settings else [],
            "telegram": tg,
        }

    def _generate_qr_data_uri(self, content: str) -> str:
        try:
            import qrcode

            img = qrcode.make(content)
            buf = BytesIO()
            img.save(buf, format="PNG")
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            return ""

    def _handle_hud_action(self, action: str, p: dict[str, Any]) -> dict[str, Any]:
        """Dispatch HUD bridge RPC actions cleanly."""
        if action == "notifyReady":
            self._bridge._js_ready = True
            self._bridge.emit("init_state", self._build_init_payload())
            self._bridge.flush_pending()
            return {"ok": True}

        if action == "submit_command":
            text = str(p.get("text") or "").strip()
            fpath = p.get("filePath") or self._current_file
            if fpath and Path(str(fpath)).exists() and "[FILE_UPLOADED]" not in text:
                p_obj = Path(str(fpath))
                size = _fmt_size(p_obj.stat().st_size)
                text = (
                    f"[FILE_UPLOADED] path={fpath} | name={p_obj.name} | "
                    f"type={p_obj.suffix.lstrip('.')} | size={size}\n{text}"
                ).strip()
            if text and self.on_text_command:
                threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()
            self._current_file = None
            return {"ok": True}

        if action == "browse_file":
            path, _ = QFileDialog.getOpenFileName(self, "Attach File for JARVIS", str(Path.home()))
            if path:
                self._on_file_selected(path)
            return {"ok": True, "path": path}

        if action == "attach_file_path":
            path = str(p.get("path") or "")
            if path and Path(path).is_file():
                self._on_file_selected(path)
            return {"ok": True}

        if action == "ingest_dropped_file":
            saved = self._ingest_dropped_file(str(p.get("name") or "file.bin"), str(p.get("dataUrl") or ""))
            return {"ok": bool(saved), "path": saved}

        if action == "clear_file":
            self._current_file = None
            return {"ok": True}

        if action == "toggle_mute":
            self._toggle_mute()
            return {"ok": True, "muted": self._muted}

        if action == "toggle_fullscreen":
            self._toggle_fullscreen()
            return {"ok": True, "fullscreen": self.isFullScreen()}

        if action == "ptt_hold":
            if callable(self.ptt_hold):
                self.ptt_hold(bool(p.get("down")))
            return {"ok": True}

        if action == "interrupt":
            if self.on_interrupt:
                self.on_interrupt()
            return {"ok": True}

        if action == "wake_toggle":
            if self.on_wake_toggle:
                self.on_wake_toggle(bool(p.get("enabled")))
            self._warm_wake_state()
            return {"ok": True}

        if action == "wake_manual":
            if self.on_wake_manual:
                self.on_wake_manual()
            self._warm_wake_state()
            return {"ok": True}

        if action == "wake_install":
            if not self.on_wake_install:
                return {"ok": False}

            def _do_install() -> None:
                try:
                    res = self.on_wake_install()
                    ok = bool(res[0]) if isinstance(res, tuple) else bool(res)
                    msg = str(res[1]) if isinstance(res, tuple) and len(res) > 1 else ""
                except Exception as exc:
                    ok, msg = False, str(exc)
                if msg:
                    self.write_log(f"SYS: {msg}")
                self._warm_wake_state()
                if not ok:
                    self.write_log("SYS: Wake word model install incomplete.")

            threading.Thread(target=_do_install, daemon=True).start()
            return {"ok": True, "installing": True}

        if action == "save_orb_preferences":
            saved = config_manager.save_orb_preferences(p)
            return {"ok": True, "orb": saved}

        if action == "resolve_confirm":
            _confirm_mod.resolve(bool(p.get("approved")))
            return {"ok": True}

        if action == "copy_text":
            txt = str(p.get("text") or "")
            self._last_own_copy = txt
            cb = QApplication.clipboard()
            if cb:
                cb.setText(txt)
            return {"ok": True}

        if action == "close_camera":
            self.stop_camera_stream()
            return {"ok": True}

        if action == "video_bounds":
            self._video_bounds = (int(p["x"]), int(p["y"]), int(p["w"]), int(p["h"]))
            if self._video_cont.isVisible():
                self._video_cont.setGeometry(*self._video_bounds)
                self._fit_video()
            return {"ok": True}

        if action == "toggle_video_mute":
            out = self._video_sound_out if self._video_split else self._video_audio
            self._set_video_muted(not bool(out and out.isMuted()))
            return {"ok": True}

        if action == "stop_video":
            self._on_video_close()
            return {"ok": True}

        if action == "submit_quiz_answer":
            return {"ok": True, **self._grade_quiz_answer(int(p.get("index", 0)), str(p.get("given") or ""))}

        if action == "finish_quiz":
            return {"ok": True, **self._finish_quiz_session()}

        if action == "hide_quiz_ui":
            self._quiz_session = None
            return {"ok": True}

        if action == "get_full_settings":
            return self._build_full_settings()

        if action == "save_settings":
            return self._apply_saved_settings(p)

        if action == "save_telegram":
            cfg = config_manager.save_telegram_config(
                bool(p.get("enabled")),
                str(p.get("bot_token") or ""),
                str(p.get("owner_user_id") or ""),
            )
            if callable(self.on_telegram_config_changed):
                self.on_telegram_config_changed()
            return {"ok": True, "status": self._telegram_status, "message": "Telegram settings updated.", "config": cfg}

        if action == "test_ollama":
            model = str(p.get("model") or config_manager.get_llm_model()).strip()

            def _check_ol() -> None:
                mgr = OllamaManager(model=model)
                ok, detail = mgr.check_readiness()
                msg = f"Ready ({model})" if ok else (detail or "Ollama unreachable")
                self._bridge.emit("ollama_test_result", {"ok": ok, "message": msg}, sticky=False)

            threading.Thread(target=_check_ol, daemon=True).start()
            return {"ok": True, "pending": True, "message": "Checking Ollama server..."}

        if action == "refresh_audio":
            return {"ok": True, "audio": self._build_audio_snapshot(refresh=True)}

        if action == "set_output_volume":
            pct = max(0, min(100, int(round(float(p.get("volume", 0.8)) * 100))))
            threading.Thread(
                target=_audio_dev_mod.set_output_volume,
                args=(pct, config_manager.get_output_device()),
                daemon=True,
            ).start()
            return {"ok": True}

        if action == "test_mic":
            dev = str(p.get("device") or "")

            def _run_mic() -> None:
                res = _audio_dev_mod.measure_input(
                    dev,
                    seconds=1.5,
                    on_level=lambda lvl: self._bridge.emit("audio_test_level", {"level": lvl}, sticky=False),
                )
                peak = float(res.get("peak", 0.0) if isinstance(res, dict) else 0.0)
                self._bridge.emit("audio_test_level", {"level": peak}, sticky=False)

            threading.Thread(target=_run_mic, daemon=True).start()
            return {"ok": True, "level": 0.0}

        if action == "test_tone":
            dev = str(p.get("device") or "")
            threading.Thread(target=_audio_dev_mod.play_tone, args=(dev,), daemon=True).start()
            return {"ok": True}

        if action == "get_memory":
            return {"ok": True, "entries": memory_manager.all_entries_for_ui()}

        if action == "forget_memory":
            memory_manager.forget(str(p.get("key") or ""), category=str(p.get("category") or "notes"))
            return {"ok": True, "entries": memory_manager.all_entries_for_ui()}

        if action == "toggle_plugin":
            config_manager.save_plugin_enabled(str(p.get("name") or ""), bool(p.get("enabled")))
            return {"ok": True}

        if action == "save_plugin_config":
            config_manager.save_plugin_config(str(p.get("namespace") or ""), dict(p.get("values") or {}))
            return {"ok": True}

        if action == "open_remote":
            if not self.on_remote_clicked:
                return {"ok": False, "message": "Dashboard server not running"}
            res = self.on_remote_clicked()
            if not res:
                return {"ok": False, "message": "Remote key unavailable"}
            url, key = res[0], res[1]
            auto_url = res[2] if len(res) > 2 else f"{url}?key={key}"
            qr_uri = self._generate_qr_data_uri(auto_url)
            self._bridge.emit("show_remote_qr", {"url": url, "key": key, "qrDataUrl": qr_uri})
            return {"ok": True, "url": url, "key": key}

        if action == "setup_save_key":
            key = str(p.get("api_key") or "").strip()
            if not key:
                return {"ok": False, "error": "API key cannot be empty"}
            os.makedirs(CONFIG_DIR, exist_ok=True)
            config_manager.save_api_keys(key)
            config_manager._patch_config(os_system=_OS)
            self._ready = True
            self._apply_state("LISTENING")
            return {"ok": True}

        if action == "setup_use_local":
            os.makedirs(CONFIG_DIR, exist_ok=True)
            config_manager._patch_config(os_system=_OS, ai_engine="local_llm")
            self._ready = True
            self.engine_controller.select_engine("local_llm")
            return {"ok": True}

        if action == "create_desktop_shortcut":
            ok, detail = _desktop_shortcut_mod.create_desktop_shortcut(marklv_dir=_BASE_DIR)
            if ok:
                self.write_log("SYS: Desktop shortcut created.")
                return {"ok": True, "path": detail, "message": "Desktop shortcut created."}
            self.write_log(f"ERR: Shortcut failed — {detail}")
            return {"ok": False, "error": detail, "message": f"Shortcut failed: {detail}"}

        if action == "local_confirm_decision":
            cbs = self._local_confirm_cbs
            self._local_confirm_cbs = None
            if cbs:
                (cbs[0] if p.get("approved") else cbs[1])()
            return {"ok": True}

        if action == "local_failure_action":
            cbs = self._local_fail_cbs
            self._local_fail_cbs = None
            if cbs:
                (cbs[0] if p.get("action") == "retry" else cbs[1])()
            return {"ok": True}

        if action == "window_start_drag":
            wh = self.windowHandle()
            if wh is not None and not self.isFullScreen():
                wh.startSystemMove()
            return {"ok": True}

        if action == "window_resize":
            wh = self.windowHandle()
            if wh is not None and not (self.isMaximized() or self.isFullScreen()):
                edges = Qt.Edge(0)
                edge_str = str(p.get("edges") or "")
                if "left" in edge_str:
                    edges |= Qt.Edge.LeftEdge
                if "right" in edge_str:
                    edges |= Qt.Edge.RightEdge
                if "top" in edge_str:
                    edges |= Qt.Edge.TopEdge
                if "bottom" in edge_str:
                    edges |= Qt.Edge.BottomEdge
                if int(edges.value if hasattr(edges, "value") else edges):
                    wh.startSystemResize(edges)
            return {"ok": True}

        if action == "window_minimize":
            self.showMinimized()
            return {"ok": True}

        if action == "window_toggle_max":
            if self.isFullScreen() or self.isMaximized():
                self.showNormal()
                self._fullscreen = False
            else:
                self.showMaximized()
            self._bridge.emit("window_state", {"maximized": self.isMaximized()})
            return {"ok": True, "maximized": self.isMaximized()}

        if action == "window_close":
            self.close()
            return {"ok": True}

        return {"ok": False, "error": f"Unknown action: {action}"}

    def _apply_saved_settings(self, p: dict[str, Any]) -> dict[str, Any]:
        old_voice = config_manager.get_voice()
        old_in = config_manager.get_input_device()
        old_out = config_manager.get_output_device()
        old_engine = config_manager.get_ai_engine()

        if p.get("gemini_api_key"):
            config_manager.save_api_keys(str(p["gemini_api_key"]).strip())
        if "ambient_grid" in p:
            config_manager.save_orb_preferences({"ambientGrid": bool(p["ambient_grid"])})
        if "brief_enabled" in p:
            config_manager.save_brief_enabled(bool(p["brief_enabled"]))
        if "push_to_talk" in p:
            enabled_ptt = bool(p["push_to_talk"])
            config_manager.save_push_to_talk_enabled(enabled_ptt)
            if self.on_push_to_talk:
                self.on_push_to_talk(enabled_ptt)
        if "autostart" in p:
            self._set_autostart(bool(p["autostart"]))
        if "wake_enabled" in p and self.on_wake_toggle:
            self.on_wake_toggle(bool(p["wake_enabled"]))

        new_voice = str(p.get("voice") or old_voice)
        if new_voice != old_voice:
            config_manager.save_voice(new_voice)
            if self.on_voice_change:
                self.on_voice_change()

        if p.get("media_resolution"):
            config_manager.save_media_resolution(str(p["media_resolution"]))
        if "thinking_enabled" in p:
            config_manager.save_thinking_enabled(bool(p["thinking_enabled"]))
        if "proactive_audio" in p:
            config_manager.save_proactive_audio_enabled(bool(p["proactive_audio"]))
        if p.get("llm_model"):
            config_manager.save_llm_model(str(p["llm_model"]).strip())
        if isinstance(p.get("turn_tuning"), dict):
            config_manager.save_turn_tuning(p["turn_tuning"])

        if p.get("provider_mode"):
            config_manager.save_providers(
                mode=str(p["provider_mode"]),
                pipeline=p.get("pipeline") if isinstance(p.get("pipeline"), dict) else None,
                creds=p.get("provider_configs") if isinstance(p.get("provider_configs"), dict) else None,
                sidecar=p.get("sidecar_provider"),
                sidecar_first=p.get("sidecar_first"),
            )

        new_in = str(p.get("input_device") or "")
        new_out = str(p.get("output_device") or "")
        if new_in != old_in:
            config_manager.save_input_device(new_in)
        if new_out != old_out:
            config_manager.save_output_device(new_out)
        if (new_in != old_in or new_out != old_out) and self.on_audio_device_change:
            self.on_audio_device_change()
        if "output_volume" in p:
            _audio_dev_mod.set_output_volume(
                max(0, min(100, int(round(float(p["output_volume"]) * 100)))), new_out
            )

        target_engine = str(p.get("ai_engine") or old_engine)
        if target_engine != old_engine and target_engine in {"gemini_live", "local_llm"}:
            self.engine_controller.select_engine(target_engine)
        elif target_engine == "providers":
            config_manager.save_provider_mode("modular")

        snap = self._build_full_settings()
        return {"ok": True, "message": "Configuration saved and applied.", "snapshot": snap}

    def notify_phone_connected(self) -> None:
        self._phone_sig.emit()

    def prompt_reconfig(self) -> None:
        self._ready = False
        self._reconfig_sig.emit()

    def set_telegram_status(self, status: str) -> None:
        self._tg_status_sig.emit(str(status or "DISABLED"))

    def _on_tg_status_slot(self, status: str) -> None:
        self._telegram_status = status
        self._bridge.emit("telegram_status", {"status": status})

    def closeEvent(self, event) -> None:  # noqa: N802
        self._closing = True
        self._cam_stop.set()
        self._audio_tmr.stop()
        self._tel_tmr.stop()
        self._clip_tmr.stop()
        self._metrics.stop()
        audio_t = getattr(self, "_audio_thread", None)
        if audio_t is not None and audio_t.is_alive():
            try:
                audio_t.join(timeout=3.0)
            except Exception:
                pass
        self._on_video_close()
        self.hud_view.cleanup()
        super().closeEvent(event)


def _proxy_prop(name: str):
    def _get(self):
        return getattr(self._win, name)

    def _set(self, cb):
        setattr(self._win, name, cb)

    return property(_get, _set)


class SpatialJarvisUI:
    """Thread-safe public API wrapper matching legacy JarvisUI for Mark-LV / DIMO."""

    def __init__(self, face_path: str = "") -> None:
        self._qt_app = QApplication.instance() or QApplication(sys.argv)
        self._win = SpatialMainWindow(face_path, config_manager.get_assistant_name())
        self._win.show()

        class _RootProxy:
            def __init__(self, qt_app: QApplication) -> None:
                self._app = qt_app

            def mainloop(self) -> None:
                sys.exit(self._app.exec())

        self.root = _RootProxy(self._qt_app)

    @property
    def muted(self) -> bool:
        return self._win.muted

    @muted.setter
    def muted(self, v: bool) -> None:
        self._win.muted = v

    @property
    def current_file(self) -> Optional[str]:
        return self._win.current_file

    @property
    def assistant_name(self) -> str:
        return self._win._assistant_name

    @property
    def engine_controller(self):
        return self._win.engine_controller

    # ── Assignable Callbacks ────────────────────────────────────────────────

    on_text_command = _proxy_prop("on_text_command")
    on_remote_clicked = _proxy_prop("on_remote_clicked")
    on_interrupt = _proxy_prop("on_interrupt")
    on_voice_change = _proxy_prop("on_voice_change")
    on_engine_change = _proxy_prop("on_engine_change")
    on_audio_device_change = _proxy_prop("on_audio_device_change")
    on_push_to_talk = _proxy_prop("on_push_to_talk")
    ptt_hold = _proxy_prop("ptt_hold")
    get_plugins = _proxy_prop("get_plugins")
    get_plugin_settings = _proxy_prop("get_plugin_settings")
    on_wake_toggle = _proxy_prop("on_wake_toggle")
    on_wake_manual = _proxy_prop("on_wake_manual")
    wake_get_state = _proxy_prop("wake_get_state")
    wake_is_ready = _proxy_prop("wake_is_ready")
    on_wake_install = _proxy_prop("on_wake_install")
    request_say = _proxy_prop("request_say")
    on_telegram_config_changed = _proxy_prop("on_telegram_config_changed")

    # ── Runtime Control Methods ─────────────────────────────────────────────

    def wait_for_api_key(self) -> None:
        # Runs inside the background _jarvis_main thread; sleep instead of calling
        # QApplication.processEvents() off the Qt GUI thread.
        while not self._win._ready:
            time.sleep(0.1)

    def set_state(self, state: str) -> None:
        self._win.set_state(state)

    def write_log(self, text: str) -> None:
        self._win.write_log(text)

    def stream_token(self, delta: str) -> None:
        self._win.stream_token(delta)

    def stream_end(self, final_text: Optional[str] = None) -> None:
        self._win.stream_end(final_text)

    def set_audio_level(self, level: float) -> None:
        self._win.set_audio_level(level)

    def push_playback_level(self, level: float, duration: float, at: float) -> None:
        self._win.push_playback_level(level, duration, at)

    def push_visemes(self, frames, hop: float, at: float) -> None:
        self._win.push_visemes(frames, hop, at)

    def clear_playback_visuals(self) -> None:
        self._win.clear_playback_visuals()

    def show_confirm(self, title: str, detail: str) -> None:
        self._win.show_confirm(title, detail)

    def hide_confirm(self) -> None:
        self._win.hide_confirm()

    def show_content(self, title: str, text: str) -> None:
        self._win.show_content(title, text)

    def show_review(self, title: str, summary: str, findings, unclear=None) -> None:
        self._win.show_review(title, summary, findings, unclear)

    def show_quiz(self, topic: str, questions, grade=None) -> None:
        self._win.show_quiz(topic, questions, grade)

    def hide_quiz(self) -> None:
        self._win.hide_quiz()

    def show_camera_frame(self, img_bytes: bytes) -> None:
        self._win.show_camera_frame(img_bytes)

    def start_camera_stream(self) -> None:
        self._win.start_camera_stream()

    def stop_camera_stream(self) -> None:
        self._win.stop_camera_stream()

    def show_video(self, source: str, title: str = "", muted: bool = True, audio_source: str = "") -> None:
        self._win.show_video(source, title, muted, audio_source)

    def stop_video(self) -> None:
        self._win.stop_video()

    def set_video_muted(self, muted: bool) -> None:
        self._win.set_video_muted(muted)

    def video_is_playing(self) -> bool:
        return self._win.video_is_playing()

    def notify_phone_connected(self) -> None:
        self._win.notify_phone_connected()

    def prompt_reconfig(self) -> None:
        self._win.prompt_reconfig()

    def set_telegram_status(self, status: str) -> None:
        self._win.set_telegram_status(status)

    def start_speaking(self) -> None:
        self.set_state("SPEAKING")

    def stop_speaking(self) -> None:
        self.set_state("LISTENING" if not self._win.muted else "STANDBY")

    def glance(self, *_args, **_kwargs) -> None:
        # Maintained for Mark-LV plugin compatibility
        return
