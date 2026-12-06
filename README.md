# DIMO

DIMO (Digital Intelligence for Multimodal Operations) is a Windows AI assistant I built to turn text and voice requests into tool actions with local Ollama inference or Gemini Live.

![DIMO desktop interface with a multicolor particle orb, voice status, and system telemetry](docs/media/dimo-spatial-hud.png)

*DIMO Spatial HUD · Windows development build*

The screenshot shows a newer development build. The code links below describe the public development snapshot on `main`.

## What I built → Where to see it

| What I built | Where to see it |
| --- | --- |
| **Stateful LangGraph orchestration.** The graph carries intent, plans, and tool results through routing, execution, and response synthesis. | [Graph](app/graph/graph.py) · [State](app/graph/state.py) · [Executor](app/nodes/loop.py) |
| **Desktop provider routing.** Mark-LV supports Gemini Live and a separate local Ollama path. The local coordinator validates tool arguments and declines non-loopback model endpoints. | [Desktop runtime](app/marklv/main.py) · [Local coordinator](app/marklv/core/local_turn_coordinator.py) · [Tests](Testing/test_local_turn_coordinator.py) |
| **A narrow integration boundary.** A fixed allowlist gives Mark-LV one read-only DIMO browser capability. The adapter rejects unexpected arguments and keeps internal exceptions out of the result. | [Adapter](app/marklv/actions/_dimo_adapter.py) · [Tests](Testing/test_dimo_adapter.py) |
| **Human approval for selected system actions.** A restart request pauses for a HUD decision. The executor stops at pending approval, and the callback runs after acceptance. | [System tool](app/tools/native/system.py) · [Approval gate](app/marklv/core/confirm.py) · [Tests](Testing/test_confirm_bridge.py) |

## Architecture

The root launcher starts the Mark-LV desktop runtime. The repository also contains DIMO's original graph and executor path.

```mermaid
flowchart TD
    HUD["Desktop: text or voice"] --> Mark["Mark-LV runtime"]
    Mark --> Ollama["Local Ollama turn"]
    Mark --> Gemini["Gemini Live session"]
    Mark --> Adapter["Read-only DIMO tab adapter"]
    Graph["Graph: route, plan, execute, respond"] --> Tools["DIMO tool registry"]
    Tools --> Gate["HUD approval for selected system actions"]
```

## Walkthrough: list the open browser tabs

1. Ask for the open tabs in DIMO's managed browser session. Mark-LV can select the `dimo_browser_list_tabs` action.
2. The action passes an empty argument object to the adapter. The adapter validates it and dispatches the single allowlisted capability, `browser.list_tabs`.
3. The browser service returns indices, titles, and URLs for existing tabs, or reports an empty session. Listing is read-only and does not navigate tabs.

[Follow the action](app/marklv/actions/dimo_browser_list_tabs.py) · [Inspect the mocked browser tests](Testing/test_dimo_adapter.py)

## Verification

The adapter and local routing suites passed **40 tests** on public commit `7ca46cb` with Python 3.13 on Windows. They use mocked dependencies and do not exercise live model, browser, or device behavior.

```powershell
python -m unittest Testing.test_dimo_adapter Testing.test_local_turn_coordinator
```

The approval links above show test cases for accepting, declining, and pausing at pending approval. This portfolio check ran the two suites named in the command. The newer Windows release candidate remains private.
