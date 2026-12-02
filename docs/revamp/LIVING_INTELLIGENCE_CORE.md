# Living Intelligence Core — implementation and validation

Implemented on the existing `v3` branch, preserving the pre-existing working tree.

## Source and scope

- `ui.py`: the existing HudCanvas and MainWindow remain the host. Plasma replaces the default reactor; the legacy face remains selectable. Header, telemetry, typography, conversation, attachment area and composer are quieter. Controls, content/quiz panels, camera/video surfaces, microphone callbacks and confirmation overlays remain connected.
- `core/living_core.py`: bounded QPainter geometry, projected 3D toroidal filaments and particles; distinct energy-ring, metallic arc and quantum styles. The ring uses one cached 256×256 diffuse bloom image per renderer, replaced on theme change. No new dependencies, GPU setup or extra threads.
- `core/visual_settings.py` and `memory/config_manager.py`: real renderer thumbnails and validated persisted preferences, merged through the existing configuration mechanism. Existing explicit face selection is preserved; unset preferences default to Plasma/Fluid/Cyan. Theme selection delegates to existing customization.
- `main.py`: two cosmetic hooks only relative to the starting working tree: timed level fallback for tiny PCM buffers and clearing visual schedules on interruption. No routing, audio samples, stream configuration or authorization changes.

## Real audio boundary

Gemini Live and local-mode Gemini TTS both feed the existing `_play_audio` queue. Its existing 20 ms RMS schedule drives the core. Short buffers now also receive a timed level schedule. Text or a SPEAKING label cannot fabricate playback. Microphone levels are used only while fresh and listening. Normal completion preserves the scheduled audio tail; interrupt clears it. Attack/release smoothing resides in the renderer.

## Original redesign checks (before video-reference revision)

- 147 tests passed together: `test_living_core`, `test_visual_preferences`, `test_living_core_audio`, `test_living_ui`, `test_telegram_adapter`, `test_local_llm_mode`, `test_local_turn_coordinator`, `test_ollama_manager`, `test_gemini_voice`.
- Production `_play_audio` was exercised with mocked output devices for live PCM and local TTS, silence, short buffers, completion and interruption. No physical audio output or cloud inference was used.
- Actual QApplication/MainWindow launched in an isolated UI harness; inspected captured window, settings and renderer state fixtures. Checked minimum window size, three styles, alternate theme colors, DPR 1/1.5/2, hidden throttling, preference persistence and text-only state behavior.
- Rendering benchmark: 120 frames at 640×640 with radius 180 averaged 12.76 ms/frame on this machine. This is a local painter benchmark, not a promise about whole-app frame rate under inference load. Visible idle uses 20 Hz, active 30 Hz, reduced motion 10 Hz; hidden windows skip renderer work and poll visibility at 4 Hz.

## Remaining live acceptance

The visual harness instantiates the production window without starting AI, Telegram or audio services. Real Gemini and Ollama sessions, physical microphone/speaker synchronization, high-DPI monitor switching, and responsiveness during simultaneous inference/tool execution have NOT been validated. The state contact sheet uses labeled deterministic amplitude fixtures, not recorded speech. These remain live acceptance checks; unit tests are not evidence of real-world audio synchronization.

No commits, staging, branch switching, dependency additions or unrelated file removal were performed. Pre-existing README whitespace remains outside this redesign.


## Video-reference revision — 2 December 2026

The owner supplied `Recording 2026-12-02 122045.mp4` (21.1 seconds) and requested a black background, white text, and a voice/mouse-reactive element like its red/blue hollow ring. Frames across the recording were inspected before implementation.

- Main surfaces are pure `#000000`, and interface text is `#ffffff`, including conversation, telemetry values, settings and the composer placeholder. Theme accents still color the core, gauge fills and borders; changing accent leaves surfaces/text black/white.
- The existing `plasma` preference key now renders the **Energy ring**: 40 evolving filament paths, 6,000 deterministic surface particles, warm upper emission, cool lower emission and an empty center. Points have three-dimensional torus coordinates, two pointer-driven rotations and perspective projection. This is a reference-inspired software renderer, not a reproduction of the video's original shader or a physical plasma simulation.
- Mouse hover gently tilts and pulls nearby strands; holding the left button increases deformation. Release/leave returns smoothly. Pointer input is cosmetic and cannot activate speaking, listening, tools or audio. Reduced motion disables pointer deformation and animated geometry while retaining real audio brightness feedback.
- Existing fresh microphone levels and timed PCM playback schedules remain the only voice inputs. No startup, model routing, Telegram, audio-device or runtime changes were needed for this revision.
- Edits in this revision: `ui.py`, `core/living_core.py`, `core/visual_settings.py`, `Testing/test_living_core.py`, `Testing/test_living_ui.py`, and this document. Existing work in other files was preserved.

Validation for this revision:

```powershell
.\.venv\Scripts\python.exe -m unittest Testing.test_living_core Testing.test_living_ui Testing.test_visual_preferences Testing.test_living_core_audio -v
git diff --check -- app/marklv/ui.py
```

**34 tests passed**. Tests cover the hollow warm/cool ring, all three styles, themes, multiple sizes/DPRs, real PCM integration with mocked devices, fresh/muted microphone state, no false text-only speech, hover/press/release/leave, invalid pointer coordinates, reduced motion and bounded bloom caching. In-memory Python compilation of all five edited Python files passed. Whitespace checks cover the added files separately; unchanged historical whitespace in `ui.py` is excluded from the scoped Git check.

The actual MainWindow and settings were launched in an isolated UI harness and captured for visual inspection. A separate eight-second renderer video demonstrates idle, speaking, hover and drag with explicitly labeled **simulated inputs**. After replacing repeated glow strokes with the cached bloom, 90 frames at 640×640 / radius 180 averaged **21.34 ms/frame** on this machine. That is a renderer benchmark, not a loaded-application frame-rate guarantee.

Physical microphone/speaker synchronization and live Gemini/Ollama sessions were not run for this revision. Restart an already-running Jarvis instance to load these Python changes; the Energy ring remains the default when no alternate visual preset is saved.


## Supplied HTML orb and JARVIS-DIMO interface revision

The current interface supersedes the earlier QPainter ring. `core/plasma_view.py` embeds an adapted local copy of the supplied HTML in Qt WebEngine. Both supplied GLSL shaders are unchanged. Three.js r128 and its MIT license are bundled under `assets/plasma/vendor`; Tailwind and Google Fonts requests are removed. Only the two bundled render assets are allowed through the view's request interceptor. No runtime objects, messages, credentials or audio capture API are exposed; the host sends numeric audio-envelope and appearance values. The original supplied root HTML is preserved.

The view is capped at 420 logical pixels, with the orb approximately 260 pixels across at its resting camera distance. Mouse hover, drag and click waves come from the supplied implementation. Real microphone/playback envelopes remain connected, and hidden/reduced-motion behavior is handled by the presentation bridge.

The product header/window and default conversation label read JARVIS-DIMO. Engine and top-right status labels are hidden. Legacy face/reactor selection and reactor presets are retired from the visible interface; source and saved preferences are preserved. The future Iron Man reactor is not implemented. Settings now scroll within small windows, and controls, dialogs and composer share black surfaces, white typography, consistent rounded controls and spacing. Existing action callbacks and confirmation behavior remain in place.

Dependency: PyQt6-WebEngine is required to display the supplied WebGL renderer faithfully inside the native UI (see the [official installation documentation](https://www.riverbankcomputing.com/software/pyqtwebengine/download)). The original Qt 6.12 environment was restored after diagnosis. The preview failure was an empty QApplication argument list, not a Qt version defect; preview harnesses now pass an application name. Production already passes sys.argv.

Validation: 40 focused tests passed for assets/request restrictions, UI, preferences, audio integration and confirmation. JavaScript syntax and scoped Git whitespace checks passed. Actual WebGL status reports 52,260 particles; actual MainWindow, settings, controls and appearance dialog were captured and inspected in an isolated UI harness. Tests use mocked devices/actions; these checks do not establish that every live provider, Telegram command, OS action or physical audio device works. No commits or pushes.
