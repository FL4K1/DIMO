# Telegram text adapter

Telegram is an optional text transport for the running Mark-LV application. Mark-LV remains the
runtime and routes requests through `MarkLVRequestHandler`: Ollama requests reuse the active `LocalTurnCoordinator`, and online requests use the shared Gemini REST text helper. Telegram does not start a second event loop, a second inference coordinator, an audio session, or a custom tool executor.

## Configuration

Set these values in the repository `.env` file:

```dotenv
TELEGRAM_ENABLED=false
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_ALLOWED_USER_ID=123456789
```

The owner ID must be one positive numeric Telegram user ID. The adapter accepts messages only from that account in a private chat. Missing or invalid values fail closed. `TELEGRAM_ENABLED` defaults to false. Direct Mark-LV startup loads `.env` before constructing the UI/runtime.

## Available remote capabilities

The remote tool list includes Mark-LV's built-in inline actions and discovered action modules, including system status, browser control, app launch/close, computer settings, files, reminders, messages, and DIMO's reviewed browser-tab listing bridge. A dedicated `share_screenshot` action sends a capture to this authorized private chat. `screen_process` and camera streaming are not exposed through Telegram. Third-party Mark-LV plugins and DIMO's general tool registry are not exposed.

The adapter applies a positive allowlist both to inference schemas and to runtime dispatch. Read-only lookups can run directly. Other tools require an inline Telegram approval tied to the owner, private chat, exact tool arguments, and a one-time expiring callback token. This includes app control, file changes, messages, screenshot sharing, restart, shutdown, and network/browser actions. A callback from any other account or chat is rejected. Pending approvals expire after 90 seconds and are cancelled on shutdown. Local Ollama mode further filters the remote tool list through Mark-LV's existing local-mode allowlist.

Telegram requests remain text-only; they do not use the microphone, Gemini Live, or TTS. Screenshot sharing is separate from model vision: the image is sent only to the authorized Telegram chat and is not attached to the model request.

Use `/start`, `/help`, and `/status` in the authorized private chat. The bot must be enabled in `.env` and Mark-LV must be running. The setup UI does not manage bot credentials or owner pairing; edit `.env` and restart Mark-LV to change these settings.

## Lifecycle and dependency

The adapter uses `python-telegram-bot` and starts its `Application` and polling updater manually inside Mark-LV's existing asyncio loop. It does not call the blocking `run_polling()` helper. The library is declared in `app/marklv/requirements.txt`, which Mark-LV's setup script installs. The repository-root `main.py` is DIMO's CLI; the Telegram adapter runs with Mark-LV when launched from `app/marklv`.

To disable the integration, set `TELEGRAM_ENABLED=false` and restart the application. The Telegram SDK is imported only when the adapter is enabled and builds its polling application; it is declared in the Mark-LV dependency list for supported deployments.

If the UI reports `ERROR (sdk_missing)`, install the dependency into the same Python installation that launches Mark-LV, then restart it. From the repository root:

```powershell
Set-Location app/marklv
python -m pip install -r requirements.txt
python main.py
```

If Mark-LV is launched by a desktop shortcut targeting `pythonw.exe`, use the sibling `python.exe` from that same installation when running the command. Installing into a different virtual environment will not fix the interpreter used by the running shortcut.
