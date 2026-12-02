"""Compact visual preferences panel. Previews use the production core renderer.

There is no preview animation timer: thumbnails repaint only when exposed or
when a preference changes. Appearance changes are reported to the host, which
owns persistence, theme selection and the live HUD.
"""
from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton,
    QSlider, QVBoxLayout, QWidget,
)

try:
    from core.living_core import LivingCore
    from memory.config_manager import normalize_visual_preferences
except ImportError:
    from app.marklv.core.living_core import LivingCore
    from app.marklv.memory.config_manager import normalize_visual_preferences


class _CorePreview(QPushButton):
    def __init__(self, style: str, title: str, parent=None):
        super().__init__(parent)
        self.style = style
        self.title = title
        self.primary = QColor("#00d4ff")
        self.background = QColor("#000000")
        self.renderer = LivingCore()
        self.setCheckable(True)
        self.setMinimumSize(76, 108)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setToolTip(f"Use {title}")

    def sizeHint(self):
        return QSize(96, 114)

    def configure(self, preferences: dict, primary: str, background: str):
        self.primary = QColor(primary)
        self.background = QColor(background)
        self.renderer.configure(dict(preferences, reactor_style=self.style))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        panel = QColor(self.background).lighter(150)
        painter.setBrush(panel)
        border = QColor(self.primary)
        border.setAlpha(150 if self.isChecked() else 35)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)
        radius = min(self.width() * 0.30, (self.height() - 32) * 0.32)
        self.renderer.paint(painter, self.width() / 2, (self.height() - 25) / 2,
                            radius, self.primary, panel)
        painter.setFont(QFont("Segoe UI", 9))
        label = QColor("#ffffff")
        painter.setPen(label)
        painter.drawText(QRectF(2, self.height() - 28, self.width() - 4, 22),
                         Qt.AlignmentFlag.AlignCenter, self.title)
        if self.hasFocus():
            painter.setPen(QPen(self.primary, 1, Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(3, 3, self.width() - 6, self.height() - 6), 8, 8)
        painter.end()


class VisualExperiencePanel(QWidget):
    """Embedded settings content; on_change receives complete validated values."""
    def __init__(self, preferences: dict, on_change: Callable[[dict], None],
                 on_theme: Callable[[], None] | None = None, parent=None,
                 primary: str = "#00d4ff", background: str = "#000000"):
        super().__init__(parent)
        self._preferences = normalize_visual_preferences(preferences)
        self._on_change = on_change
        self._primary = primary
        self._background = background
        self.setFont(QFont("Segoe UI", 10))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        title = QLabel("Visual experience")
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.DemiBold))
        layout.addWidget(title)
        subtitle = QLabel("Light, motion and voice.")
        subtitle.setProperty("secondary", True)
        layout.addWidget(subtitle)

        row = QHBoxLayout()
        row.setSpacing(7)
        self._styles = QButtonGroup(self)
        self._previews = {}
        for style, label in (("plasma", "Energy ring"), ("arc", "Arc"), ("quantum", "Quantum")):
            preview = _CorePreview(style, label, self)
            self._styles.addButton(preview)
            self._previews[style] = preview
            preview.clicked.connect(lambda checked, s=style: self._change("reactor_style", s))
            row.addWidget(preview, 1)
        layout.addLayout(row)

        layout.addWidget(QLabel("Speaking response"))
        self._speaking = QComboBox()
        self._speaking.addItem("Fluid pulse", "fluid")
        self._speaking.addItem("Reactive wave", "wave")
        self._speaking.setAccessibleName("Speaking animation")
        self._speaking.setToolTip("Both styles follow actual audio playback.")
        self._speaking.currentIndexChanged.connect(
            lambda _: self._change("speaking_style", self._speaking.currentData()))
        layout.addWidget(self._speaking)

        self._sliders = {}
        self._values = {}
        for key, label in (("energy_intensity", "Energy"), ("animation_intensity", "Motion")):
            labels = QHBoxLayout()
            labels.addWidget(QLabel(label))
            labels.addStretch()
            value_label = QLabel()
            value_label.setProperty("secondary", True)
            labels.addWidget(value_label)
            layout.addLayout(labels)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 100)
            slider.setAccessibleName(f"{label} intensity")
            # A keyboard step or mouse release commits the preference. Moving
            # the thumb updates its label without writing config every pixel.
            slider.setTracking(False)
            slider.valueChanged.connect(lambda value, k=key: self._change(k, value / 100))
            slider.sliderMoved.connect(lambda value, w=value_label: w.setText(f"{value}%"))
            layout.addWidget(slider)
            self._sliders[key] = slider
            self._values[key] = value_label

        self._reduced = QCheckBox("Reduce motion")
        self._reduced.setToolTip("Keep the core calm, with gentle audio illumination.")
        self._reduced.toggled.connect(lambda value: self._change("reduced_motion", value))
        layout.addWidget(self._reduced)
        if on_theme is not None:
            theme = QPushButton("Color theme  →")
            theme.setCursor(Qt.CursorShape.PointingHandCursor)
            theme.clicked.connect(lambda: on_theme())
            layout.addWidget(theme)
        self.set_palette(primary, background)
        self.set_preferences(self._preferences)

    def set_palette(self, primary: str, background: str):
        self._primary, self._background = primary, background
        self.setStyleSheet(f"""
            VisualExperiencePanel {{ background: transparent; }}
            QLabel, QCheckBox {{ color: #ffffff; background: transparent; border: none; }}
            QLabel[secondary="true"] {{ color: #ffffff; }}
            QComboBox, QPushButton {{ color: #ffffff; background: {background};
                border: 1px solid #263540; border-radius: 6px; padding: 7px; }}
            QComboBox:focus, QPushButton:hover {{ border-color: {primary}; }}
            QComboBox QAbstractItemView {{ background: {background}; color: #ffffff;
                selection-background-color: #22323d; }}
            QSlider::groove:horizontal {{ height: 3px; background: #263540; border-radius: 1px; }}
            QSlider::sub-page:horizontal {{ background: {primary}; border-radius: 1px; }}
            QSlider::handle:horizontal {{ background: #ffffff; width: 12px;
                margin: -5px 0; border-radius: 6px; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid #526572;
                border-radius: 4px; background: {background}; }}
            QCheckBox::indicator:checked {{ background: {primary}; border-color: {primary}; }}
        """)
        for preview in self._previews.values():
            preview.configure(self._preferences, primary, background)

    def set_preferences(self, preferences: dict):
        self._preferences = normalize_visual_preferences(preferences)
        self._previews[self._preferences["reactor_style"]].setChecked(True)
        self._speaking.blockSignals(True)
        self._speaking.setCurrentIndex(self._speaking.findData(self._preferences["speaking_style"]))
        self._speaking.blockSignals(False)
        for key, slider in self._sliders.items():
            slider.blockSignals(True)
            value = round(self._preferences[key] * 100)
            slider.setValue(value)
            slider.blockSignals(False)
            self._values[key].setText(f"{value}%")
        self._reduced.blockSignals(True)
        self._reduced.setChecked(self._preferences["reduced_motion"])
        self._reduced.blockSignals(False)
        self._sliders["animation_intensity"].setEnabled(not self._preferences["reduced_motion"])
        for preview in self._previews.values():
            preview.configure(self._preferences, self._primary, self._background)

    def _change(self, key: str, value):
        values = dict(self._preferences, **{key: value})
        self.set_preferences(values)
        self._on_change(dict(self._preferences))


class OrbAppearancePanel(VisualExperiencePanel):
    """Current appearance controls; the retired reactor presets stay hidden."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for preview in self._previews.values():
            preview.hide()
        self._speaking.hide()
        for label in self.findChildren(QLabel):
            if label.text() == 'Speaking response':
                label.hide()
            elif label.text() == 'Visual experience':
                label.setText('Appearance')
            elif label.text() == 'Light, motion and voice.':
                label.setText('Plasma orb · responds to your voice and mouse')
