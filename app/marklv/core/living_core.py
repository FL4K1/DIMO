"""A filament energy ring, rendered with bounded QPainter geometry.

The renderer consumes an amplitude supplied by the playback/microphone bridge;
it never generates audio levels. Idle motion is deliberately independent of
that envelope. Everything is painted in logical coordinates, so Qt applies the
display's device pixel ratio without a second raster scaling step.
"""
from __future__ import annotations

import math
import random
from typing import Any

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient


DEFAULT_PREFERENCES = {
    "reactor_style": "plasma",
    "speaking_style": "fluid",
    "energy_intensity": 0.55,
    "animation_intensity": 0.45,
    "reduced_motion": False,
}
_TAU = math.tau
# Unit-circle lookup is shared across instances, including settings thumbnails.
_CIRCLE = tuple((math.cos(i * _TAU / 96), math.sin(i * _TAU / 96)) for i in range(97))
_PARTICLES = tuple((i * 2.3999632297, 0.38 + (i * 0.137) % 0.57) for i in range(17))
# Stable samples on the surface of a thin torus. No per-frame random flicker.
_rng = random.Random(73)
_FIELD = tuple((_rng.random() * _TAU, _rng.random() * _TAU,
                0.45 + _rng.random() * 0.75) for _ in range(6000))
del _rng


def _unit(value: Any, fallback: float) -> float:
    try:
        value = float(value)
        return max(0.0, min(1.0, value)) if math.isfinite(value) else fallback
    except (ValueError, TypeError):
        return fallback


def _alpha(color: QColor, alpha: float) -> QColor:
    out = QColor(color)
    out.setAlphaF(max(0.0, min(1.0, alpha)))
    return out


def _mix(a: QColor, b: QColor, amount: float) -> QColor:
    amount = max(0.0, min(1.0, amount))
    return QColor.fromRgbF(
        a.redF() * (1 - amount) + b.redF() * amount,
        a.greenF() * (1 - amount) + b.greenF() * amount,
        a.blueF() * (1 - amount) + b.blueF() * amount,
    )


class LivingCore:
    """Three materials, one real audio envelope, and cosmetic pointer input.

    ``speaking`` is the actual playback flag, never a text-generation state.
    The state string by itself cannot activate the speaking visual. A muted
    microphone does not suppress assistant playback. No timers or threads are
    owned here; the visible widget schedules ``step`` and ``paint``.
    """

    def __init__(self) -> None:
        self.preferences = dict(DEFAULT_PREFERENCES)
        self.amplitude = 0.0
        self.phase = 0.0
        self.state = "idle"
        self.speaking = False
        self.muted = False
        self._activity = 0.0
        self.pointer = (0.0, 0.0)
        self._pointer_target = (0.0, 0.0)
        self._pointer_active = False
        self._pointer_pressed = False
        self._pointer_energy = 0.0
        self._bloom = None
        self._bloom_color = None

    def set_pointer(self, x: float, y: float, active: bool = True,
                    pressed: bool = False) -> None:
        """Canvas coordinates relative to the ring radius; cosmetic input only."""
        try:
            x, y = float(x), float(y)
        except (TypeError, ValueError):
            active = False
            x = y = 0.0
        if not math.isfinite(x) or not math.isfinite(y):
            active = False
            x = y = 0.0
        self._pointer_active = bool(active)
        self._pointer_pressed = bool(pressed and active)
        self._pointer_target = (max(-1.8, min(1.8, x)), max(-1.8, min(1.8, y))) if active else (0., 0.)

    def configure(self, preferences: dict) -> None:
        incoming = preferences if isinstance(preferences, dict) else {}
        merged = {**self.preferences, **incoming}
        style = merged.get("reactor_style")
        behavior = merged.get("speaking_style")
        self.preferences = {
            "reactor_style": style if style in {"plasma", "arc", "quantum"} else "plasma",
            "speaking_style": behavior if behavior in {"fluid", "wave"} else "fluid",
            "energy_intensity": _unit(merged.get("energy_intensity"), 0.55),
            "animation_intensity": _unit(merged.get("animation_intensity"), 0.45),
            "reduced_motion": merged.get("reduced_motion") is True,
        }

    def step(self, dt: float, level: float, state: str, speaking: bool, muted: bool = False) -> None:
        try:
            dt = float(dt)
        except (TypeError, ValueError):
            dt = 0.0
        dt = max(0.0, min(0.25, dt)) if math.isfinite(dt) else 0.0
        follow = 1.0 - math.exp(-dt / 0.14)
        self.pointer = tuple(a + (b - a) * follow for a, b in zip(self.pointer, self._pointer_target))
        target_energy = (1.8 if self._pointer_pressed else 1.0) if self._pointer_active else 0.0
        self._pointer_energy += (target_energy - self._pointer_energy) * follow
        self.speaking = bool(speaking)
        self.muted = bool(muted)
        raw = str(state or "idle").lower().strip()
        if self.speaking:
            self.state = "speaking"
        elif any(word in raw for word in ("error", "failed", "unavailable")):
            self.state = "error"
        elif any(word in raw for word in ("think", "process", "transcrib", "connect", "initial")):
            self.state = "thinking"
        elif "listen" in raw and not muted:
            self.state = "listening"
        else:
            self.state = "idle"
        target = _unit(level, 0.0) if self.speaking or (self.state == "listening" and not muted) else 0.0
        tau = 0.055 if target > self.amplitude else 0.24
        self.amplitude += (target - self.amplitude) * (1.0 - math.exp(-dt / tau))
        activity = {"idle": 0.0, "listening": 0.12, "thinking": 0.42,
                    "speaking": 0.08, "error": 0.0}[self.state]
        self._activity += (activity - self._activity) * (1 - math.exp(-dt / 0.5))
        if not self.preferences["reduced_motion"]:
            rate = 0.24 + self._activity * 0.45 + self.amplitude * 0.55
            self.phase = (self.phase + dt * rate * self.preferences["animation_intensity"]) % (_TAU * 120)

    def paint(self, painter: QPainter, cx: float, cy: float, radius: float,
              primary: QColor, background: QColor) -> None:
        if radius <= 0 or not math.isfinite(radius):
            return
        p = painter
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.translate(cx, cy)
        p.scale(radius, radius)
        primary = QColor(primary)
        if self.state == "error":
            primary = _mix(primary, QColor("#f18086"), 0.83)
        energy = self.preferences["energy_intensity"]
        motion = self.preferences["animation_intensity"]
        reduced = self.preferences["reduced_motion"]
        amp = self.amplitude
        breath = 0.0 if reduced else math.sin(self.phase * 1.4) * 0.008 * motion
        expansion = 0.0 if reduced else amp * motion * (0.075 if self.preferences["speaking_style"] == "fluid" else 0.022)
        p.scale(1 + breath + expansion, 1 + breath + expansion)
        light = 0.60 + energy * 0.45 + amp * 0.28 + self._activity * 0.12

        # The halo fades into the host's own background; there is no square
        # image edge or texture-size dependency when the theme or DPI changes.
        style = self.preferences["reactor_style"]
        if style != "plasma":
            halo = QRadialGradient(QPointF(0, 0.02), 1.38)
            halo.setColorAt(0, _alpha(primary, 0.11 * light))
            halo.setColorAt(0.53, _alpha(primary, 0.09 * light))
            halo.setColorAt(0.75, _alpha(primary, 0.025 * light))
            halo.setColorAt(1, _alpha(primary, 0))
            p.setBrush(halo)
            p.drawEllipse(QRectF(-1.38, -1.36, 2.76, 2.76))
        if style == "arc":
            self._arc(p, primary, background, light)
        elif style == "quantum":
            self._quantum(p, primary, background, light)
        else:
            self._plasma(p, primary, background, light)
        if self.preferences["speaking_style"] == "wave" and amp > 0.005 and not reduced:
            self._wave(p, primary, amp * motion)
        p.restore()

    def _sphere(self, p: QPainter, color: QColor, bg: QColor, light: float) -> None:
        body = QRadialGradient(QPointF(-0.23, -0.28), 1.3, QPointF(-0.3, -0.35))
        body.setColorAt(0, _mix(color, QColor("#eefbff"), 0.42))
        body.setColorAt(0.28, _mix(color, bg, 0.18))
        body.setColorAt(0.56, _mix(color, bg, 0.68))
        body.setColorAt(0.82, _mix(color, bg, 0.92))
        body.setColorAt(1, _mix(color, bg, 0.98))
        p.setBrush(body)
        p.drawEllipse(QRectF(-1, -1, 2, 2))

    @staticmethod
    def _clip_sphere(p: QPainter, radius: float = 1.0) -> None:
        clip = QPainterPath()
        clip.addEllipse(QRectF(-radius, -radius, 2 * radius, 2 * radius))
        p.setClipPath(clip, Qt.ClipOperation.IntersectClip)

    def _plasma(self, p: QPainter, color: QColor, bg: QColor, light: float) -> None:
        """Projected 3D filament torus, inspired by the owner's video reference.

        The middle stays empty. Warm/cool emission, translucent rear strands,
        perspective and a thin particle shell give the ring depth. The field is
        deterministic and bounded; no images, browser or graphics context needed.
        """
        reduced = self.preferences["reduced_motion"]
        motion = 0.0 if reduced else self.preferences["animation_intensity"]
        phase = self.phase
        amp = self.amplitude * motion
        px, py = self.pointer
        attraction = self._pointer_energy * motion
        yaw, pitch = px * 0.28 * attraction, -py * 0.22 * attraction
        sy, cy = math.sin(yaw), math.cos(yaw)
        sx, cx = math.sin(pitch), math.cos(pitch)

        # Default cyan accent yields the reference's ember / electric-blue pair.
        # Other accents rotate this pair while the host stays black and white.
        hue = color.hsvHueF()
        shift = (hue - QColor("#00d4ff").hsvHueF()) if hue >= 0 else 0.0
        def tint(hex_color):
            value = QColor(hex_color)
            return QColor.fromHsvF((value.hsvHueF() + shift) % 1., value.hsvSaturationF(), value.valueF())
        warm, cool = tint("#ff5035"), tint("#4565ff")
        gradient = QLinearGradient(QPointF(0, -1.12), QPointF(0, 1.12))
        for stop, value in ((0., warm), (.075, tint("#ff9d89")), (.16, warm),
                            (.43, tint("#6b364d")), (.58, tint("#373c83")),
                            (.84, cool), (.925, tint("#79d7ff")), (1., cool)):
            gradient.setColorAt(stop, value)

        def project(theta, tube, spread=1.0):
            ct, st = math.cos(theta), math.sin(theta)
            # Coherent low-frequency shape plus small, flowing turbulent folds.
            warp = (0.018 * math.sin(3 * theta + phase * .8)
                    + 0.012 * math.sin(7 * theta - phase * 1.2)
                    + 0.006 * math.sin(13 * theta + phase * 1.7))
            flutter = (math.sin(17 * theta - phase * 2.5 + tube * 2) * .006
                       + math.sin(43 * theta + tube * 7 - phase * 3) * .0025)
            voice = amp * (.055 * math.sin(6 * theta + phase * 3)
                           + .028 * math.sin(11 * theta - phase * 2))
            distance = (ct - px) ** 2 + (st - py) ** 2
            pull = attraction * .24 * math.exp(-distance / .20)
            thickness = (.025 + .035 * abs(st) ** 5 + amp * .028) * spread
            twist = tube + theta * 3 + phase * .9
            radius = 1.0 + warp + flutter + voice + pull + thickness * math.cos(twist)
            x, y, z = ct * radius, st * radius, thickness * math.sin(twist)
            # Two rotations and a perspective divide, not a flattened ellipse.
            x, z = x * cy + z * sy, -x * sy + z * cy
            y, z = y * cx - z * sx, y * sx + z * cx
            perspective = 3.8 / (3.8 - z)
            return QPointF(x * perspective, y * perspective), z

        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        p.setBrush(Qt.BrushStyle.NoBrush)
        # One small cached light texture replaces repeated broad path strokes.
        # Only the diffuse bloom is rasterized; all visible strands stay vector.
        if self._bloom is None or self._bloom_color != color.rgba():
            bloom = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
            bloom.fill(Qt.GlobalColor.transparent)
            bp = QPainter(bloom)
            bp.translate(128, 128)
            bp.scale(102.4, 102.4)
            mask = QRadialGradient(QPointF(0, 0), 1.25)
            for stop, opacity in ((0., 0.), (.61, 0.), (.68, .01), (.73, .045),
                                  (.77, .14), (.8, .25), (.83, .14), (.87, .045),
                                  (.92, .01), (1., 0.)):
                mask.setColorAt(stop, _alpha(QColor("#ffffff"), opacity))
            bp.setPen(Qt.PenStyle.NoPen)
            bp.setBrush(mask)
            bp.drawEllipse(QRectF(-1.25, -1.25, 2.5, 2.5))
            bp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            bp.fillRect(QRectF(-1.25, -1.25, 2.5, 2.5), gradient)
            bp.end()
            self._bloom, self._bloom_color = bloom, color.rgba()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setOpacity(min(1., light))
        p.drawImage(QRectF(-1.25, -1.25, 2.5, 2.5), self._bloom)

        # Concentrated emission at the two poles, fading into the black space.
        p.setPen(Qt.PenStyle.NoPen)
        p.setOpacity(1.)
        for theta, pole in ((-math.pi / 2 + .08 * math.sin(phase), warm),
                            (math.pi / 2 + .08 * math.cos(phase * .7), cool)):
            center, _ = project(theta, 0., 0.)
            glow = QRadialGradient(center, .24)
            glow.setColorAt(0., _alpha(_mix(pole, QColor("#ffffff"), .65), .42 * light))
            glow.setColorAt(.20, _alpha(pole, .21 * light))
            glow.setColorAt(.55, _alpha(pole, .055 * light))
            glow.setColorAt(1., _alpha(pole, 0.))
            p.setBrush(glow)
            p.drawEllipse(center, .24, .24)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Each continuous filament winds around the torus cross-section.
        for strand in range(40):
            path = QPainterPath()
            tube = strand * _TAU / 40
            for i in range(161):
                theta = i * _TAU / 160
                point, _ = project(theta, tube + .22 * math.sin(theta * 9 + strand + phase))
                if i == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            p.setOpacity(min(1., (.40 + (strand % 4) * .06) * light))
            p.setPen(QPen(gradient, .0023 if strand % 5 else .0035))
            p.drawPath(path)

        # Fine grains are batched by depth, preserving a soft rear surface and
        # crisp front emission with only three draw calls for all 6,000 points.
        points = [[], [], []]
        for theta, tube, spread in _FIELD:
            point, depth = project(theta + phase * .045, tube, spread)
            points[0 if depth < -.02 else (2 if depth > .02 else 1)].append(point)
        for group, opacity, size in zip(points, (.35, .60, .85), (.0024, .0030, .0036)):
            p.setOpacity(min(1., opacity * light))
            p.setPen(QPen(gradient, size, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPoints(*group)
        p.restore()

    def _arc(self, p: QPainter, color: QColor, bg: QColor, light: float) -> None:
        # A single machined annulus with two bevels; eight purposeful vents.
        metal = QLinearGradient(QPointF(-0.7, -1), QPointF(0.7, 1))
        for at, c in ((0, "#c1d2dd"), (0.17, "#263b49"), (0.39, "#090f17"),
                      (0.65, "#617d8c"), (0.8, "#17232d"), (1, "#081018")):
            metal.setColorAt(at, _mix(QColor(c), color, 0.08))
        ring = QPainterPath()
        ring.setFillRule(Qt.FillRule.OddEvenFill)
        ring.addEllipse(QRectF(-1, -1, 2, 2))
        ring.addEllipse(QRectF(-0.77, -0.77, 1.54, 1.54))
        p.setBrush(metal)
        p.setPen(QPen(_alpha(color, 0.12), 0.008))
        p.drawPath(ring)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_alpha(QColor("#e9f8ff"), 0.2), 0.006))
        p.drawEllipse(QRectF(-0.98, -0.98, 1.96, 1.96))
        p.setPen(QPen(_alpha(color, 0.62 * light), 0.013))
        p.drawEllipse(QRectF(-0.755, -0.755, 1.51, 1.51))
        for i in range(8):
            p.save()
            p.rotate(i * 45)
            p.setPen(QPen(_alpha(bg, 0.92), 0.052, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, -0.82), QPointF(0, -0.92))
            p.setPen(QPen(_alpha(color, 0.67 * light), 0.012, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, -0.83), QPointF(0, -0.89))
            p.restore()
        p.save()
        p.scale(0.69, 0.69)
        self._sphere(p, color, bg, light)
        g = QRadialGradient(QPointF(-0.08, -0.12), 0.95)
        g.setColorAt(0, _alpha(QColor("#f0fdff"), 0.98))
        g.setColorAt(0.27, _alpha(_mix(color, QColor("#ffffff"), 0.72), 0.85 * light))
        g.setColorAt(0.59, _alpha(color, 0.35 * light))
        g.setColorAt(1, _alpha(color, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QRectF(-1, -1, 2, 2))
        p.setPen(QPen(_alpha(color, 0.28), 0.006))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(3):
            p.save()
            p.rotate(120 * i + self.phase * 3)
            curve = QPainterPath(QPointF(0, -0.52))
            curve.cubicTo(0.75, -0.2, 0.48, 0.65, 0, 0.52)
            p.drawPath(curve)
            p.restore()
        p.restore()

    def _quantum(self, p: QPainter, color: QColor, bg: QColor, light: float) -> None:
        g = QRadialGradient(QPointF(-0.26, -0.3), 1.42)
        g.setColorAt(0, _mix(color, bg, 0.77))
        g.setColorAt(0.48, _mix(color, bg, 0.94))
        g.setColorAt(0.77, _mix(color, bg, 0.98))
        g.setColorAt(1, bg)
        p.setBrush(g)
        p.drawEllipse(QRectF(-0.96, -0.96, 1.92, 1.92))
        for i in range(2):
            path = QPainterPath()
            tilt = -0.55 + i * 1.15
            for j, (x, y) in enumerate(_CIRCLE):
                squeeze = 0.40 + 0.07 * math.sin(self.phase * 0.5 + i)
                z = y * squeeze
                xp = x * math.cos(tilt) - z * math.sin(tilt)
                yp = x * math.sin(tilt) + z * math.cos(tilt)
                if j == 0:
                    path.moveTo(xp, yp)
                else:
                    path.lineTo(xp, yp)
            grad = QLinearGradient(QPointF(-1, -0.7), QPointF(1, 0.7))
            grad.setColorAt(0, _alpha(color, 0.03))
            grad.setColorAt(0.42, _alpha(color, 0.45 * light))
            grad.setColorAt(0.53, _alpha(QColor("#e9fcff"), 0.7 * light))
            grad.setColorAt(1, _alpha(color, 0.04))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(grad, 0.011))
            p.drawPath(path)
        nucleus = QRadialGradient(QPointF(-0.08, -0.07), 0.51)
        nucleus.setColorAt(0, _alpha(QColor("#edfcff"), 0.85 * light))
        nucleus.setColorAt(0.14, _alpha(color, 0.62 * light))
        nucleus.setColorAt(0.42, _alpha(color, 0.13 * light))
        nucleus.setColorAt(1, _alpha(color, 0))
        p.setBrush(nucleus)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(-0.6, -0.6, 1.2, 1.2))
        self._particles(p, color, light, outside=False)

    def _particles(self, p: QPainter, color: QColor, light: float, outside: bool) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        for i, (angle, distance) in enumerate(_PARTICLES):
            if outside and i % 3:
                continue
            t = angle + self.phase * (0.12 + i * 0.008)
            r = (1.06 + (distance - 0.38) * 0.27) if outside else distance
            x, y = math.cos(t) * r, math.sin(t) * r * (0.88 if outside else 0.76)
            depth = 0.3 + 0.7 * (math.sin(t + 1) + 1) / 2
            p.setBrush(_alpha(color, 0.48 * depth * light))
            size = 0.004 + depth * 0.005
            p.drawEllipse(QPointF(x, y), size, size)

    def _wave(self, p: QPainter, color: QColor, amplitude: float) -> None:
        # Only the measured envelope can produce the radial deformation.
        path = QPainterPath()
        for i, (x, y) in enumerate(_CIRCLE):
            angle = i * _TAU / 96
            radius = 1.04 + amplitude * 0.065 * math.sin(angle * 7 + self.phase * 3)
            if i == 0:
                path.moveTo(x * radius, y * radius)
            else:
                path.lineTo(x * radius, y * radius)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_alpha(color, min(0.38, amplitude)), 0.006))
        p.drawPath(path)
