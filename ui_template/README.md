# DIMO / Mark-LV Frontend Design Sandbox & Template

This directory provides an isolated, standalone frontend sandbox for designing, prototyping, and testing new UI concepts for DIMO / Mark-LV **without needing to run the backend, cloud APIs, Ollama, audio devices, or speech models**.

---

## 🚀 Quick Start

Run the interactive sandbox directly from the project root:

```powershell
python ui_template/ui_preview.py
```

---

## 🎨 What You Can Experiment With

### 1. Live Theme Switcher
Use the top dropdown to test themes in real time:
- **Jarvis Cyan (Classic)**: Iconic stark cyan on deep obsidian.
- **Stark Mark VII (Gold & Crimson)**: Iron Man armor HUD with amber highlights.
- **Cyberpunk Neon (Violet & Pink)**: High-contrast synthwave aesthetic.
- **Matrix Emerald (Phosphor Green)**: Retro terminal phosphor green.
- **Stealth Minimal (Slate & Platinum)**: Clean aerospace card UI.
- **Deep Space (Navy & Glacier)**: Modern cobalt and glacier palette.

### 2. Multi-Layout Architectures
Toggle between different layout styles using the **Layout Architecture** dropdown:
- **Layout 1: Classic Iron Man HUD**: Central rotating radar/arc reactor centerpiece flanked by system diagnostics with chat log below.
- **Layout 2: Dual-Column Tactical Console**: Left-hand sidebar for visualizer + diagnostics + quick toggles; right-hand main stage for conversation transcript and prompt.
- **Layout 3: Minimal Floating Glass Deck**: Modern floating card style with clean edges and compact visualizer.

### 3. Interactive Simulations
Use the bottom toolbar to simulate runtime activity without any LLM or mic:
- **`+ User Query`**: Injects simulated user requests into the chat.
- **`+ Jarvis Reply`**: Injects styled assistant replies.
- **`+ Tool Action`**: Simulates system tool call execution badges (`browser_control`, `file_processor`, etc.).
- **`Cycle State`**: Switches assistant state between `IDLE`, `LISTENING`, `THINKING`, and `SPEAKING` to preview animations.
- **`Show Overlay Modal`**: Opens the glassmorphic security confirmation gate dialog.

---

## 📂 File Structure

```text
ui_template/
├── theme_tokens.py   # Color palettes, typography, corner styles, and design tokens
├── ui_preview.py     # Standalone PyQt6 interactive sandbox application
└── README.md         # Documentation & guide (this file)
```

---

## 🛠️ How to Customize & Create New Designs

### A. Add or Edit Color Themes
Open [`theme_tokens.py`](file:///c:/Users/Mudit%20Joshi/Desktop/Projects/DIMO/ui_template/theme_tokens.py). You can adjust any token:
```python
"My Custom Theme": ThemeTokens(
    name="My Custom Theme",
    pri="#ff0055",             # Primary accent color
    pri_dim="rgba(255, 0, 85, 120)",
    pri_gho="rgba(255, 0, 85, 25)",
    bg="#050005",              # Window background
    panel="#100010",           # Container cards
    panel_alt="#180018",       # Secondary inputs / fields
    border="rgba(255, 0, 85, 60)",
    border_b="rgba(255, 0, 85, 160)",
    border_radius=8,           # 0 for sharp cyber edges, 8-16 for modern cards
    text="#ffffff",
    acc="#ffaa00",
    ...
)
```

### B. Customize the HUD Visualizer
Open [`ui_preview.py`](file:///c:/Users/Mudit%20Joshi/Desktop/Projects/DIMO/ui_template/ui_preview.py) and navigate to `class HudVisualizer`:
- Modify `paintEvent()` to draw custom geometry (hexagonal grids, audio spectrum bars, circular rings, or waveforms).
- Adjust `_animate_tick()` to speed up or slow down pulse and rotation animations.

### C. Customize Chat Bubbles & Typography
In [`ui_preview.py`](file:///c:/Users/Mudit%20Joshi/Desktop/Projects/DIMO/ui_template/ui_preview.py), locate `class ChatFeed`:
- Inside `append_message()`, edit the inline HTML/CSS templates for `user`, `assistant`, `tool`, or `sys` messages to experiment with speech bubbles, side borders, or timestamps.

### D. Tweak Stylesheets (QSS)
In `UIPreviewWindow.apply_theme()`, customize buttons, inputs, scrollbars, and container borders.

---

## 🔄 Applying Your Chosen Design Back to DIMO

Once you find the design you like best:
1. Share the theme tokens or layout preferences.
2. The chosen styles map 1-to-1 to:
   - Palette & Theme: `app/marklv/ui.py` (`class C` and `apply_ui_accent`)
   - Visualizer: `app/marklv/ui.py` (`class HudCanvas`)
   - Chat Feed: `app/marklv/ui.py` (`class LogWidget`)
   - Telemetry Gauges: `app/marklv/ui.py` (`class MetricBar`)
   - Dialog Overlays: `app/marklv/ui.py` (`class _HudOverlay`)
