"""
theme_tokens.py - Design Tokens & Presets for DIMO / Mark-LV Frontend
=====================================================================

Modify this file to test new color schemes, fonts, border styles, and visual weights.
Each theme defines colors, typography, border styling, and glow effects used throughout
the UI template.
"""

from dataclasses import dataclass
from typing import Dict


@dataclass
class ThemeTokens:
    name: str
    
    # Primary accent & glow
    pri: str             # Main accent color (cyan, amber, green, etc.)
    pri_dim: str         # 50% opacity / dimmer tone for subtle elements
    pri_gho: str         # 10-15% opacity ghost tone for hover states and subtle fills
    pri_glow: str        # Shadow/glow rgba color
    
    # Backgrounds & Panels
    bg: str              # Main window background (e.g. deep obsidian or dark slate)
    bg_translucent: str  # Semi-transparent background for overlays
    panel: str           # Card / container background
    panel_alt: str       # Secondary panel / input box background
    
    # Borders
    border: str          # Subtle border color
    border_b: str        # Highlighted / active border color
    border_radius: int   # Corner radius for cards, inputs, overlays (e.g. 4, 8, 12)
    border_width: int    # Border width in pixels (1 or 2)
    
    # Text colors
    text: str            # High-contrast primary text
    text_med: str        # Medium-contrast text (labels, secondary info)
    text_dim: str        # Dim / metadata text (timestamps, hints)
    
    # Status & Alerts
    acc: str             # Warning / Alert accent (e.g. orange / gold)
    err: str             # Error accent (e.g. crimson / red)
    ok: str              # Success accent (e.g. emerald / green)
    
    # Typography
    font_mono: str       # Monospace font for HUD, logs, metrics (e.g. 'Courier New', 'Consolas', 'JetBrains Mono')
    font_sans: str       # Clean UI font (e.g. 'Segoe UI', 'Inter', 'Roboto')
    
    # Cyber aesthetic flags
    corner_brackets: bool # Draw tech corner brackets on panels
    scanline_effect: bool # Subtle CRT / HUD scanline texture


# ─────────────────────────────────────────────────────────────────────────────
# PRESET THEMES
# ─────────────────────────────────────────────────────────────────────────────

THEMES: Dict[str, ThemeTokens] = {
    "Jarvis Cyan (Classic)": ThemeTokens(
        name="Jarvis Cyan (Classic)",
        pri="#00d4ff",
        pri_dim="rgba(0, 212, 255, 120)",
        pri_gho="rgba(0, 212, 255, 25)",
        pri_glow="rgba(0, 212, 255, 80)",
        bg="#000407",
        bg_translucent="rgba(0, 6, 12, 245)",
        panel="#000b14",
        panel_alt="#00101d",
        border="rgba(0, 212, 255, 60)",
        border_b="rgba(0, 212, 255, 160)",
        border_radius=4,
        border_width=1,
        text="#e6f7ff",
        text_med="rgba(230, 247, 255, 180)",
        text_dim="rgba(230, 247, 255, 110)",
        acc="#ff6b00",
        err="#ff2244",
        ok="#00ff88",
        font_mono="Consolas, 'Courier New', monospace",
        font_sans="'Segoe UI', Roboto, sans-serif",
        corner_brackets=True,
        scanline_effect=False,
    ),
    
    "Stark Mark VII (Gold & Crimson)": ThemeTokens(
        name="Stark Mark VII (Gold & Crimson)",
        pri="#ffb300",
        pri_dim="rgba(255, 179, 0, 130)",
        pri_gho="rgba(255, 179, 0, 30)",
        pri_glow="rgba(255, 179, 0, 90)",
        bg="#0c0402",
        bg_translucent="rgba(16, 6, 3, 248)",
        panel="#180b06",
        panel_alt="#221009",
        border="rgba(255, 179, 0, 70)",
        border_b="rgba(255, 179, 0, 180)",
        border_radius=6,
        border_width=1,
        text="#fff6e5",
        text_med="rgba(255, 246, 229, 185)",
        text_dim="rgba(255, 246, 229, 115)",
        acc="#ff4500",
        err="#ff1a1a",
        ok="#ffd700",
        font_mono="'Lucida Console', Consolas, monospace",
        font_sans="'Segoe UI', sans-serif",
        corner_brackets=True,
        scanline_effect=False,
    ),

    "Cyberpunk Neon (Violet & Pink)": ThemeTokens(
        name="Cyberpunk Neon (Violet & Pink)",
        pri="#d946ef",
        pri_dim="rgba(217, 70, 239, 130)",
        pri_gho="rgba(217, 70, 239, 30)",
        pri_glow="rgba(217, 70, 239, 90)",
        bg="#07020d",
        bg_translucent="rgba(11, 4, 18, 248)",
        panel="#130822",
        panel_alt="#1d0c33",
        border="rgba(217, 70, 239, 70)",
        border_b="rgba(217, 70, 239, 180)",
        border_radius=8,
        border_width=1,
        text="#fdf4ff",
        text_med="rgba(253, 244, 255, 190)",
        text_dim="rgba(253, 244, 255, 120)",
        acc="#06b6d4",
        err="#f43f5e",
        ok="#10b981",
        font_mono="Consolas, 'Cascadia Code', monospace",
        font_sans="'Segoe UI', Roboto, sans-serif",
        corner_brackets=False,
        scanline_effect=False,
    ),

    "Matrix Emerald (Phosphor Green)": ThemeTokens(
        name="Matrix Emerald (Phosphor Green)",
        pri="#10b981",
        pri_dim="rgba(16, 185, 129, 130)",
        pri_gho="rgba(16, 185, 129, 25)",
        pri_glow="rgba(16, 185, 129, 80)",
        bg="#010a05",
        bg_translucent="rgba(2, 14, 7, 248)",
        panel="#04180d",
        panel_alt="#072414",
        border="rgba(16, 185, 129, 65)",
        border_b="rgba(16, 185, 129, 175)",
        border_radius=3,
        border_width=1,
        text="#e6fcf2",
        text_med="rgba(230, 252, 242, 180)",
        text_dim="rgba(230, 252, 242, 110)",
        acc="#eab308",
        err="#ef4444",
        ok="#34d399",
        font_mono="'Courier New', Consolas, monospace",
        font_sans="'Segoe UI', sans-serif",
        corner_brackets=True,
        scanline_effect=True,
    ),

    "Stealth Minimal (Slate & Platinum)": ThemeTokens(
        name="Stealth Minimal (Slate & Platinum)",
        pri="#38bdf8",
        pri_dim="rgba(56, 189, 248, 120)",
        pri_gho="rgba(56, 189, 248, 20)",
        pri_glow="rgba(56, 189, 248, 70)",
        bg="#0f172a",
        bg_translucent="rgba(15, 23, 42, 250)",
        panel="#1e293b",
        panel_alt="#334155",
        border="rgba(148, 163, 184, 50)",
        border_b="rgba(56, 189, 248, 160)",
        border_radius=10,
        border_width=1,
        text="#f8fafc",
        text_med="rgba(248, 250, 252, 190)",
        text_dim="rgba(248, 250, 252, 120)",
        acc="#f59e0b",
        err="#ef4444",
        ok="#22c55e",
        font_mono="Consolas, 'Cascadia Code', monospace",
        font_sans="'Segoe UI Variable', 'Segoe UI', sans-serif",
        corner_brackets=False,
        scanline_effect=False,
    ),

    "Deep Space (Navy & Glacier)": ThemeTokens(
        name="Deep Space (Navy & Glacier)",
        pri="#60a5fa",
        pri_dim="rgba(96, 165, 250, 120)",
        pri_gho="rgba(96, 165, 250, 25)",
        pri_glow="rgba(96, 165, 250, 80)",
        bg="#030712",
        bg_translucent="rgba(3, 7, 18, 250)",
        panel="#0b1329",
        panel_alt="#131e3d",
        border="rgba(96, 165, 250, 50)",
        border_b="rgba(96, 165, 250, 150)",
        border_radius=8,
        border_width=1,
        text="#eff6ff",
        text_med="rgba(239, 246, 255, 180)",
        text_dim="rgba(239, 246, 255, 110)",
        acc="#fbbf24",
        err="#f87171",
        ok="#4ade80",
        font_mono="Consolas, monospace",
        font_sans="'Segoe UI', sans-serif",
        corner_brackets=False,
        scanline_effect=False,
    ),
}

DEFAULT_THEME = "Jarvis Cyan (Classic)"
