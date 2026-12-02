"""
ui_preview.py - Standalone Frontend Template & Sandbox for DIMO / Mark-LV
========================================================================

Run directly with:
    python ui_template/ui_preview.py

This sandbox lets you experiment with:
1. Color schemes and theme tokens (swap instantly from the top toolbar).
2. Layout architectures (Center-HUD vs Dual-Column Console vs Clean Minimal).
3. Visual styling (borders, corner brackets, glow, fonts, metric bars).
4. Interactive simulations (chatting, thinking, tool calls, modal dialogs).

NO API keys, microphone hardware, or local LLM instances are required.
"""

from __future__ import annotations

import math
import random
import sys
import time
from typing import Optional

from PyQt6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

# Load our design tokens and presets
try:
    from theme_tokens import DEFAULT_THEME, THEMES, ThemeTokens
except ImportError:
    from ui_template.theme_tokens import DEFAULT_THEME, THEMES, ThemeTokens


# ─────────────────────────────────────────────────────────────────────────────
# 1. ANIMATED HUD VISUALIZER (Arc Reactor / Waveform / Radar)
# ─────────────────────────────────────────────────────────────────────────────
class HudVisualizer(QWidget):
    """
    Centerpiece visualizer that draws animated rings, radar arcs, and audio waves.
    You can customize the shapes, radius, and rotation speed inside paintEvent().
    """

    def __init__(self, theme: ThemeTokens, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setMinimumSize(180, 180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        self._angle = 0.0
        self._pulse = 0.0
        self._pulse_dir = 1
        self._state = "IDLE"  # "IDLE", "LISTENING", "THINKING", "SPEAKING"
        self._audio_level = 0.15

        # 30 FPS animation timer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate_tick)
        self._timer.start(33)

    def set_theme(self, theme: ThemeTokens):
        self.theme = theme
        self.update()

    def set_state(self, state: str):
        self._state = state
        self.update()

    def set_audio_level(self, level: float):
        self._audio_level = max(0.05, min(1.0, level))
        self.update()

    def _animate_tick(self):
        # Rotation speeds according to state
        speed = 1.0
        if self._state == "THINKING":
            speed = 4.0
        elif self._state == "SPEAKING":
            speed = 2.5
        elif self._state == "LISTENING":
            speed = 1.8

        self._angle = (self._angle + speed) % 360.0

        # Breathing pulse simulation
        self._pulse += 0.03 * self._pulse_dir
        if self._pulse > 1.0:
            self._pulse = 1.0
            self._pulse_dir = -1
        elif self._pulse < 0.0:
            self._pulse = 0.0
            self._pulse_dir = 1

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        radius = min(cx, cy) - 16

        if radius <= 10:
            return

        c_pri = QColor(self.theme.pri)
        c_glow = QColor(self.theme.pri_glow)

        # 1. Subtle Radial Glow in Center
        grad = QRadialGradient(cx, cy, radius * 0.8)
        grad.setColorAt(0.0, QColor(c_pri.red(), c_pri.green(), c_pri.blue(), int(40 + 30 * self._pulse)))
        grad.setColorAt(0.6, QColor(c_pri.red(), c_pri.green(), c_pri.blue(), 10))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(QRect(0, 0, w, h), grad)

        # 2. Outer Dashed Tech Ring
        pen_outer = QPen(QColor(self.theme.border), 1, Qt.PenStyle.DashLine)
        p.setPen(pen_outer)
        p.drawEllipse(QPointF(cx, cy), radius, radius)

        # 3. Rotating Radar Arcs
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle)
        
        pen_arc = QPen(c_pri, 2, Qt.PenStyle.SolidLine)
        p.setPen(pen_arc)
        arc_rect = QRectF(-radius * 0.85, -radius * 0.85, radius * 1.7, radius * 1.7)
        p.drawArc(arc_rect, 0, 70 * 16)
        p.drawArc(arc_rect, 180 * 16, 70 * 16)

        # Counter-rotating inner ring
        p.rotate(-self._angle * 2.2)
        pen_inner_arc = QPen(QColor(self.theme.border_b), 1.5)
        p.setPen(pen_inner_arc)
        inner_rect = QRectF(-radius * 0.65, -radius * 0.65, radius * 1.3, radius * 1.3)
        p.drawArc(inner_rect, 45 * 16, 50 * 16)
        p.drawArc(inner_rect, 225 * 16, 50 * 16)
        p.restore()

        # 4. Center Audio Waveform Circle
        pulse_r = radius * (0.35 + 0.15 * self._pulse + 0.25 * self._audio_level)
        pen_core = QPen(c_pri, 2)
        p.setPen(pen_core)
        p.setBrush(QColor(c_pri.red(), c_pri.green(), c_pri.blue(), int(30 + 50 * self._audio_level)))
        p.drawEllipse(QPointF(cx, cy), pulse_r, pulse_r)

        # 5. Status Label in Center
        p.setPen(QColor(self.theme.text))
        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        status_text = self._state
        p.drawText(QRectF(cx - 60, cy - 10, 120, 20), Qt.AlignmentFlag.AlignCenter, status_text)


# ─────────────────────────────────────────────────────────────────────────────
# 2. SYSTEM TELEMETRY GAUGE (MetricBar)
# ─────────────────────────────────────────────────────────────────────────────
class MetricGauge(QWidget):
    """
    Displays system diagnostics (CPU, GPU, RAM, NET) with stylized progress bars.
    """

    def __init__(self, label: str, theme: ThemeTokens, parent=None):
        super().__init__(parent)
        self.label_text = label
        self.theme = theme
        self.current_val = 0

        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(8)

        self._lbl = QLabel(label)
        self._lbl.setFixedWidth(38)
        self._lbl.setFont(QFont("Consolas", 8, QFont.Weight.Bold))

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(6)

        self._val_lbl = QLabel("0%")
        self._val_lbl.setFixedWidth(38)
        self._val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._val_lbl.setFont(QFont("Consolas", 8))

        lay.addWidget(self._lbl)
        lay.addWidget(self._bar)
        lay.addWidget(self._val_lbl)

        self.apply_theme(theme)

    def set_value(self, val: int):
        self.current_val = max(0, min(100, val))
        self._bar.setValue(self.current_val)
        self._val_lbl.setText(f"{self.current_val}%")

    def apply_theme(self, t: ThemeTokens):
        self.theme = t
        self._lbl.setStyleSheet(f"color: {t.text_med}; background: transparent;")
        self._val_lbl.setStyleSheet(f"color: {t.text}; background: transparent;")
        self._bar.setStyleSheet(f"""
            QProgressBar {{
                background: {t.panel_alt};
                border: 1px solid {t.border};
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: {t.pri};
                border-radius: 2px;
            }}
        """)


# ─────────────────────────────────────────────────────────────────────────────
# 3. CHAT LOG / ACTIVITY FEED WIDGET
# ─────────────────────────────────────────────────────────────────────────────
class ChatFeed(QTextEdit):
    """
    The conversation feed. Displays user turns, assistant replies, and system events.
    Custom HTML styling can be configured inside append_message().
    """

    def __init__(self, theme: ThemeTokens, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setReadOnly(True)
        self.apply_theme(theme)

    def apply_theme(self, t: ThemeTokens):
        self.theme = t
        self.setStyleSheet(f"""
            QTextEdit {{
                background-color: {t.panel};
                color: {t.text};
                border: {t.border_width}px solid {t.border};
                border-radius: {t.border_radius}px;
                padding: 10px;
                font-family: {t.font_mono};
                font-size: 11px;
                line-height: 1.4;
            }}
            QScrollBar:vertical {{
                background: {t.panel_alt};
                width: 6px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {t.border_b};
                min-height: 20px;
                border-radius: 3px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)

    def append_message(self, speaker: str, text: str, msg_type: str = "normal"):
        """
        msg_type: "user", "assistant", "sys", "tool", "error"
        """
        t = self.theme
        ts = time.strftime("%H:%M:%S")

        if msg_type == "user":
            html = f"""
            <div style="margin-bottom: 8px;">
                <span style="color: {t.text_dim}; font-size: 9px;">[{ts}]</span>
                <span style="color: {t.acc}; font-weight: bold;"> You:</span>
                <div style="color: {t.text}; padding: 4px 8px; margin-top: 2px; background: {t.pri_gho}; border-left: 2px solid {t.acc}; border-radius: 3px;">
                    {text}
                </div>
            </div>
            """
        elif msg_type == "assistant":
            html = f"""
            <div style="margin-bottom: 8px;">
                <span style="color: {t.text_dim}; font-size: 9px;">[{ts}]</span>
                <span style="color: {t.pri}; font-weight: bold;"> JARVIS:</span>
                <div style="color: {t.text}; padding: 4px 8px; margin-top: 2px; background: {t.panel_alt}; border-left: 2px solid {t.pri}; border-radius: 3px;">
                    {text}
                </div>
            </div>
            """
        elif msg_type == "sys":
            html = f"""
            <div style="margin-bottom: 6px; color: {t.text_dim}; font-size: 10px;">
                <span style="color: {t.pri_dim}; font-weight: bold;">SYS ▸</span> {text}
            </div>
            """
        elif msg_type == "tool":
            html = f"""
            <div style="margin-bottom: 6px; color: {t.ok}; font-size: 10px; background: {t.panel_alt}; padding: 3px 6px; border-radius: 2px;">
                <span style="color: {t.ok}; font-weight: bold;">⚡ ACTION:</span> {text}
            </div>
            """
        elif msg_type == "error":
            html = f"""
            <div style="margin-bottom: 6px; color: {t.err}; font-size: 10px;">
                <span style="color: {t.err}; font-weight: bold;">❌ ERROR:</span> {text}
            </div>
            """
        else:
            html = f"<div style='color: {t.text};'>{speaker}: {text}</div>"

        self.append(html)
        # Scroll to bottom
        sb = self.verticalScrollBar()
        if sb:
            sb.setValue(sb.maximum())


# ─────────────────────────────────────────────────────────────────────────────
# 4. MODAL / CONFIRMATION OVERLAY TEMPLATE
# ─────────────────────────────────────────────────────────────────────────────
class SampleOverlay(QWidget):
    """
    Template for popups, confirmation banners, and configuration drawers.
    Floats in the center of the window with translucent glassmorphic styling.
    """

    action_completed = pyqtSignal(bool)

    def __init__(self, title: str, message: str, theme: ThemeTokens, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(420)
        self.apply_theme(theme)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        hdr = QLabel("SECURITY CONFIRMATION GATE")
        hdr.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {theme.acc}; background: transparent;")
        lay.addWidget(hdr)

        ttl = QLabel(title)
        ttl.setWordWrap(True)
        ttl.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        ttl.setStyleSheet(f"color: {theme.text}; background: transparent;")
        lay.addWidget(ttl)

        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setFont(QFont("Consolas", 9))
        msg_lbl.setStyleSheet(f"color: {theme.text_med}; background: transparent;")
        lay.addWidget(msg_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        confirm_btn = QPushButton("▸ CONFIRM ACTION")
        confirm_btn.setFixedHeight(32)
        confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        confirm_btn.setStyleSheet(f"""
            QPushButton {{
                background: {theme.pri_gho};
                color: {theme.pri};
                border: 1px solid {theme.pri};
                border-radius: {theme.border_radius}px;
                font-family: {theme.font_mono};
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {theme.pri};
                color: {theme.bg};
            }}
        """)
        confirm_btn.clicked.connect(lambda: self._close(True))

        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setFixedHeight(32)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {theme.text_med};
                border: 1px solid {theme.border};
                border-radius: {theme.border_radius}px;
                font-family: {theme.font_mono};
            }}
            QPushButton:hover {{
                border-color: {theme.border_b};
                color: {theme.text};
            }}
        """)
        cancel_btn.clicked.connect(lambda: self._close(False))

        btn_row.addWidget(confirm_btn)
        btn_row.addWidget(cancel_btn)
        lay.addLayout(btn_row)

    def _close(self, result: bool):
        self.action_completed.emit(result)
        self.hide()
        self.deleteLater()

    def apply_theme(self, t: ThemeTokens):
        self.theme = t
        self.setStyleSheet(f"""
            SampleOverlay {{
                background-color: {t.bg_translucent};
                border: 1px solid {t.pri};
                border-radius: {t.border_radius + 2}px;
            }}
        """)


# ─────────────────────────────────────────────────────────────────────────────
# 5. MAIN PREVIEW WINDOW & LAYOUT EXPERIMENTER
# ─────────────────────────────────────────────────────────────────────────────
class UIPreviewWindow(QMainWindow):
    """
    Main sandbox window.
    Hosts theme selectors, layout switchers, and simulated runtime interactions.
    """

    def __init__(self):
        super().__init__()
        self.current_theme = THEMES[DEFAULT_THEME]
        self._sim_metric_timer = QTimer(self)

        self.setWindowTitle("DIMO / Mark-LV Frontend Design Sandbox")
        self.resize(1100, 720)
        self.setMinimumSize(850, 550)

        # Root container
        self._root = QWidget(self)
        self.setCentralWidget(self._root)
        self._root_lay = QVBoxLayout(self._root)
        self._root_lay.setContentsMargins(14, 10, 14, 12)
        self._root_lay.setSpacing(10)

        # 1. Top Designer Control Bar (Themes & Layout Switcher)
        self._build_designer_bar()

        # 2. Main Layout Stack (lets you switch between Layout A, B, C)
        self._stack = QStackedWidget(self)
        self._root_lay.addWidget(self._stack, stretch=1)

        # Create Layout 1: Classic Iron Man HUD
        self._layout_hud = self._build_layout_hud()
        self._stack.addWidget(self._layout_hud)

        # Create Layout 2: Dual-Column Tactical Console
        self._layout_console = self._build_layout_console()
        self._stack.addWidget(self._layout_console)

        # Create Layout 3: Minimal Card Deck
        self._layout_minimal = self._build_layout_minimal()
        self._stack.addWidget(self._layout_minimal)

        # 3. Bottom Simulation Bar
        self._build_simulation_bar()

        # Apply default theme
        self.apply_theme(self.current_theme)

        # Setup telemetry simulation
        self._sim_metric_timer.timeout.connect(self._tick_simulation)
        self._sim_metric_timer.start(1200)

        # Add initial sample chat logs
        self._seed_sample_conversation()

    # ─────────────────────────────────────────────────────────────────────────
    # DESIGNER CONTROL BAR (Top of screen)
    # ─────────────────────────────────────────────────────────────────────────
    def _build_designer_bar(self):
        bar = QFrame()
        bar.setObjectName("DesignerBar")
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(8, 6, 8, 6)
        bar_lay.setSpacing(10)

        title = QLabel("🎨 FRONTEND DESIGN SANDBOX")
        title.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        bar_lay.addWidget(title)

        bar_lay.addSpacing(10)
        theme_lbl = QLabel("THEME PRESET:")
        theme_lbl.setFont(QFont("Consolas", 8))
        bar_lay.addWidget(theme_lbl)

        self._theme_combo = QComboBox()
        self._theme_combo.addItems(list(THEMES.keys()))
        self._theme_combo.currentTextChanged.connect(self._on_theme_picked)
        bar_lay.addWidget(self._theme_combo)

        bar_lay.addSpacing(10)
        layout_lbl = QLabel("LAYOUT ARCHITECTURE:")
        layout_lbl.setFont(QFont("Consolas", 8))
        bar_lay.addWidget(layout_lbl)

        self._layout_combo = QComboBox()
        self._layout_combo.addItems([
            "1. Classic Iron Man HUD (Center Radar)",
            "2. Dual-Column Tactical Console",
            "3. Minimal Floating Glass Deck"
        ])
        self._layout_combo.currentIndexChanged.connect(self._on_layout_picked)
        bar_lay.addWidget(self._layout_combo)

        bar_lay.addStretch()

        self._status_pill = QLabel("STATUS: IDLE")
        self._status_pill.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        bar_lay.addWidget(self._status_pill)

        self._root_lay.addWidget(bar)

    # ─────────────────────────────────────────────────────────────────────────
    # LAYOUT 1: CLASSIC IRON MAN HUD (Center Arc Focus)
    # ─────────────────────────────────────────────────────────────────────────
    def _build_layout_hud(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top Section: Left Telemetry, Center Arc Visualizer, Right Telemetry
        top_split = QHBoxLayout()
        top_split.setSpacing(10)

        # Left metrics panel
        self._hud_left_panel = QFrame()
        self._hud_left_panel.setObjectName("HudCard")
        l_lay = QVBoxLayout(self._hud_left_panel)
        l_lay.setContentsMargins(10, 8, 10, 8)
        l_title = QLabel("CORE TELEMETRY")
        l_title.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        l_lay.addWidget(l_title)

        self._g_cpu_1 = MetricGauge("CPU", self.current_theme)
        self._g_gpu_1 = MetricGauge("GPU", self.current_theme)
        l_lay.addWidget(self._g_cpu_1)
        l_lay.addWidget(self._g_gpu_1)
        l_lay.addStretch()
        top_split.addWidget(self._hud_left_panel, stretch=1)

        # Center Visualizer
        self._vis_1 = HudVisualizer(self.current_theme)
        top_split.addWidget(self._vis_1, stretch=2)

        # Right metrics panel
        self._hud_right_panel = QFrame()
        self._hud_right_panel.setObjectName("HudCard")
        r_lay = QVBoxLayout(self._hud_right_panel)
        r_lay.setContentsMargins(10, 8, 10, 8)
        r_title = QLabel("SYSTEM LOAD")
        r_title.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        r_lay.addWidget(r_title)

        self._g_mem_1 = MetricGauge("MEM", self.current_theme)
        self._g_net_1 = MetricGauge("NET", self.current_theme)
        r_lay.addWidget(self._g_mem_1)
        r_lay.addWidget(self._g_net_1)
        r_lay.addStretch()
        top_split.addWidget(self._hud_right_panel, stretch=1)

        lay.addLayout(top_split, stretch=1)

        # Bottom Section: Conversation feed & input prompt
        self._chat_1 = ChatFeed(self.current_theme)
        lay.addWidget(self._chat_1, stretch=2)

        # Command input
        input_row = QHBoxLayout()
        self._input_1 = QLineEdit()
        self._input_1.setPlaceholderText("Enter command or question for Jarvis...")
        self._input_1.returnPressed.connect(lambda: self._on_user_send(self._input_1, self._chat_1))

        send_btn_1 = QPushButton("SEND ▸")
        send_btn_1.setFixedWidth(90)
        send_btn_1.clicked.connect(lambda: self._on_user_send(self._input_1, self._chat_1))

        input_row.addWidget(self._input_1)
        input_row.addWidget(send_btn_1)
        lay.addLayout(input_row)

        return w

    # ─────────────────────────────────────────────────────────────────────────
    # LAYOUT 2: DUAL-COLUMN TACTICAL CONSOLE
    # ─────────────────────────────────────────────────────────────────────────
    def _build_layout_console(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Left Column: Visualizer, Status, Quick Controls
        left_col = QFrame()
        left_col.setObjectName("HudCard")
        left_col.setFixedWidth(340)
        l_lay = QVBoxLayout(left_col)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(10)

        l_hdr = QLabel("JARVIS TACTICAL HUD")
        l_hdr.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        l_lay.addWidget(l_hdr)

        self._vis_2 = HudVisualizer(self.current_theme)
        self._vis_2.setFixedHeight(220)
        l_lay.addWidget(self._vis_2)

        self._g_cpu_2 = MetricGauge("CPU", self.current_theme)
        self._g_gpu_2 = MetricGauge("GPU", self.current_theme)
        self._g_mem_2 = MetricGauge("MEM", self.current_theme)
        self._g_net_2 = MetricGauge("NET", self.current_theme)
        l_lay.addWidget(self._g_cpu_2)
        l_lay.addWidget(self._g_gpu_2)
        l_lay.addWidget(self._g_mem_2)
        l_lay.addWidget(self._g_net_2)

        l_lay.addStretch()

        # Engine mode badge
        engine_badge = QLabel("ACTIVE ENGINE: LOCAL OLLAMA (QWEN2.5 7B)")
        engine_badge.setFont(QFont("Consolas", 7))
        l_lay.addWidget(engine_badge)

        lay.addWidget(left_col)

        # Right Column: Large Chat Area & Command Prompt
        right_col = QVBoxLayout()
        right_col.setSpacing(10)

        self._chat_2 = ChatFeed(self.current_theme)
        right_col.addWidget(self._chat_2, stretch=1)

        input_row = QHBoxLayout()
        self._input_2 = QLineEdit()
        self._input_2.setPlaceholderText("Type a command or instruction...")
        self._input_2.returnPressed.connect(lambda: self._on_user_send(self._input_2, self._chat_2))

        send_btn_2 = QPushButton("TRANSMIT ▸")
        send_btn_2.setFixedWidth(100)
        send_btn_2.clicked.connect(lambda: self._on_user_send(self._input_2, self._chat_2))

        input_row.addWidget(self._input_2)
        input_row.addWidget(send_btn_2)
        right_col.addLayout(input_row)

        lay.addLayout(right_col, stretch=1)
        return w

    # ─────────────────────────────────────────────────────────────────────────
    # LAYOUT 3: MINIMAL FLOATING GLASS DECK
    # ─────────────────────────────────────────────────────────────────────────
    def _build_layout_minimal(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(40, 20, 40, 20)
        lay.setSpacing(12)

        # Floating center card
        card = QFrame()
        card.setObjectName("HudCard")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(24, 20, 24, 20)
        c_lay.setSpacing(14)

        top_bar = QHBoxLayout()
        title = QLabel("AI ASSISTANT HUD")
        title.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        top_bar.addWidget(title)
        top_bar.addStretch()

        self._vis_3 = HudVisualizer(self.current_theme)
        self._vis_3.setFixedSize(140, 140)

        top_bar.addWidget(self._vis_3)
        c_lay.addLayout(top_bar)

        self._chat_3 = ChatFeed(self.current_theme)
        c_lay.addWidget(self._chat_3, stretch=1)

        input_row = QHBoxLayout()
        self._input_3 = QLineEdit()
        self._input_3.setPlaceholderText("Ask anything...")
        self._input_3.returnPressed.connect(lambda: self._on_user_send(self._input_3, self._chat_3))

        send_btn_3 = QPushButton("SEND")
        send_btn_3.setFixedWidth(80)
        send_btn_3.clicked.connect(lambda: self._on_user_send(self._input_3, self._chat_3))

        input_row.addWidget(self._input_3)
        input_row.addWidget(send_btn_3)
        c_lay.addLayout(input_row)

        lay.addWidget(card)
        return w

    # ─────────────────────────────────────────────────────────────────────────
    # SIMULATION CONTROLS BAR (Bottom of screen)
    # ─────────────────────────────────────────────────────────────────────────
    def _build_simulation_bar(self):
        bar = QFrame()
        bar.setObjectName("SimBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(8)

        lbl = QLabel("TEST SIMULATIONS:")
        lbl.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        lay.addWidget(lbl)

        btn_user = QPushButton("+ User Query")
        btn_user.clicked.connect(self._sim_user_query)
        lay.addWidget(btn_user)

        btn_reply = QPushButton("+ Jarvis Reply")
        btn_reply.clicked.connect(self._sim_jarvis_reply)
        lay.addWidget(btn_reply)

        btn_tool = QPushButton("+ Tool Action")
        btn_tool.clicked.connect(self._sim_tool_action)
        lay.addWidget(btn_tool)

        btn_state = QPushButton("Cycle State")
        btn_state.clicked.connect(self._sim_cycle_state)
        lay.addWidget(btn_state)

        btn_dialog = QPushButton("Show Overlay Modal")
        btn_dialog.clicked.connect(self._sim_show_overlay)
        lay.addWidget(btn_dialog)

        lay.addStretch()

        clear_btn = QPushButton("Clear Feed")
        clear_btn.clicked.connect(self._clear_chats)
        lay.addWidget(clear_btn)

        self._root_lay.addWidget(bar)

    # ─────────────────────────────────────────────────────────────────────────
    # THEME APPLICATION (Stylesheets / QSS)
    # ─────────────────────────────────────────────────────────────────────────
    def apply_theme(self, t: ThemeTokens):
        """
        <!-- EDIT HERE TO TWEAK GENERAL STYLESHEET RULES -->
        """
        self.current_theme = t
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {t.bg};
            }}
            #DesignerBar {{
                background-color: {t.panel};
                border: 1px solid {t.border};
                border-radius: {t.border_radius}px;
            }}
            #SimBar {{
                background-color: {t.panel};
                border: 1px solid {t.border};
                border-radius: {t.border_radius}px;
            }}
            #HudCard {{
                background-color: {t.panel};
                border: {t.border_width}px solid {t.border};
                border-radius: {t.border_radius}px;
            }}
            QLabel {{
                color: {t.text};
                font-family: {t.font_mono};
            }}
            QComboBox {{
                background-color: {t.panel_alt};
                color: {t.text};
                border: 1px solid {t.border};
                border-radius: {t.border_radius}px;
                padding: 4px 10px;
                font-family: {t.font_mono};
                font-size: 10px;
            }}
            QComboBox::drop-down {{
                border: none;
                width: 20px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {t.panel};
                color: {t.text};
                selection-background-color: {t.pri};
                selection-color: {t.bg};
                border: 1px solid {t.border_b};
            }}
            QLineEdit {{
                background-color: {t.panel};
                color: {t.text};
                border: 1px solid {t.border};
                border-radius: {t.border_radius}px;
                padding: 8px 12px;
                font-family: {t.font_mono};
                font-size: 11px;
            }}
            QLineEdit:focus {{
                border: 1px solid {t.pri};
            }}
            QPushButton {{
                background-color: {t.panel_alt};
                color: {t.pri};
                border: 1px solid {t.border};
                border-radius: {t.border_radius}px;
                padding: 5px 12px;
                font-family: {t.font_mono};
                font-size: 10px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {t.pri_gho};
                border-color: {t.pri};
                color: {t.text};
            }}
            QPushButton:pressed {{
                background-color: {t.pri};
                color: {t.bg};
            }}
        """)

        # Propagate theme to visualizers, chats, and gauges
        for v in [self._vis_1, self._vis_2, self._vis_3]:
            v.set_theme(t)

        for c in [self._chat_1, self._chat_2, self._chat_3]:
            c.apply_theme(t)

        for g in [self._g_cpu_1, self._g_gpu_1, self._g_mem_1, self._g_net_1,
                  self._g_cpu_2, self._g_gpu_2, self._g_mem_2, self._g_net_2]:
            g.apply_theme(t)

    # ─────────────────────────────────────────────────────────────────────────
    # EVENT HANDLERS & SIMULATION HELPERS
    # ─────────────────────────────────────────────────────────────────────────
    def _on_theme_picked(self, name: str):
        if name in THEMES:
            self.apply_theme(THEMES[name])

    def _on_layout_picked(self, index: int):
        self._stack.setCurrentIndex(index)

    def _on_user_send(self, line_edit: QLineEdit, chat_feed: ChatFeed):
        txt = line_edit.text().strip()
        if not txt:
            return
        line_edit.clear()
        self._append_to_all_chats("You", txt, "user")

        # Simulate automated reply after 600ms
        QTimer.singleShot(600, lambda: self._sim_reply_for_query(txt))

    def _append_to_all_chats(self, speaker: str, text: str, msg_type: str = "normal"):
        for c in [self._chat_1, self._chat_2, self._chat_3]:
            c.append_message(speaker, text, msg_type)

    def _clear_chats(self):
        for c in [self._chat_1, self._chat_2, self._chat_3]:
            c.clear()

    def _sim_user_query(self):
        queries = [
            "Check system performance and list running background tasks.",
            "Open browser and find the latest releases on GitHub.",
            "Switch LLM mode to local Qwen 2.5 7B model.",
            "What is the current CPU temperature and memory consumption?",
        ]
        self._append_to_all_chats("You", random.choice(queries), "user")

    def _sim_jarvis_reply(self):
        replies = [
            "All systems nominal. CPU utilization is at 18%, GPU operating at 42°C.",
            "Executing action: retrieved 8 open browser tabs. Ready for instructions.",
            "Switched to local Ollama inference. Network offline fallback active.",
            "Telemetry reports zero security anomalies in current runtime session.",
        ]
        self._append_to_all_chats("JARVIS", random.choice(replies), "assistant")

    def _sim_reply_for_query(self, query: str):
        self._append_to_all_chats(
            "JARVIS",
            f"Understood, sir. Processing your request: '{query[:40]}...'",
            "assistant"
        )

    def _sim_tool_action(self):
        actions = [
            "browser_control: tabs_listed -> 5 tabs active",
            "computer_settings: resolution set to 2560x1440@144Hz",
            "file_processor: analyzed 14 code artifacts in workspace",
            "system_monitor: snapshot saved to memory log",
        ]
        self._append_to_all_chats("SYS", random.choice(actions), "tool")

    def _sim_cycle_state(self):
        states = ["IDLE", "LISTENING", "THINKING", "SPEAKING"]
        curr = self._vis_1._state
        next_state = states[(states.index(curr) + 1) % len(states)]
        for v in [self._vis_1, self._vis_2, self._vis_3]:
            v.set_state(next_state)
            v.set_audio_level(0.8 if next_state == "SPEAKING" else 0.2)
        self._status_pill.setText(f"STATUS: {next_state}")

    def _sim_show_overlay(self):
        ov = SampleOverlay(
            title="Authorize System Reboot?",
            message="This action will terminate active desktop processes and restart the machine.",
            theme=self.current_theme,
            parent=self._root
        )
        # Center in window
        ov.adjustSize()
        x = max(0, (self._root.width() - ov.width()) // 2)
        y = max(0, (self._root.height() - ov.height()) // 2)
        ov.setGeometry(x, y, ov.width(), ov.height())
        ov.show()
        ov.raise_()

        def _on_done(res: bool):
            self._append_to_all_chats("SYS", f"Confirmation gate resolved: {res}", "sys")

        ov.action_completed.connect(_on_done)

    def _tick_simulation(self):
        cpu = random.randint(12, 45)
        gpu = random.randint(5, 30)
        mem = random.randint(48, 62)
        net = random.randint(2, 28)

        for g_cpu, g_gpu, g_mem, g_net in [
            (self._g_cpu_1, self._g_gpu_1, self._g_mem_1, self._g_net_1),
            (self._g_cpu_2, self._g_gpu_2, self._g_mem_2, self._g_net_2)
        ]:
            g_cpu.set_value(cpu)
            g_gpu.set_value(gpu)
            g_mem.set_value(mem)
            g_net.set_value(net)

    def _seed_sample_conversation(self):
        self._append_to_all_chats("SYS", "DIMO v3 Neural Interface initialized.", "sys")
        self._append_to_all_chats("You", "Jarvis, run diagnostics on current system state.", "user")
        self._append_to_all_chats("SYS", "system_monitor: query telemetry -> status OK", "tool")
        self._append_to_all_chats("JARVIS", "All core services online. Local LLM coordinator ready. How may I assist you today, sir?", "assistant")


# ─────────────────────────────────────────────────────────────────────────────
# LAUNCHER
# ─────────────────────────────────────────────────────────────────────────────
def main():
    app = QApplication.instance() or QApplication(sys.argv)
    win = UIPreviewWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
