"""Channel-aware text requests routed through Mark-LV's existing engines.

This module owns the boundary between a text request and Mark-LV inference. It
does not create model clients or duplicate action implementations. Local turns
use the runtime's initialized LocalTurnCoordinator; online turns use the
shared Gemini text inference helper in core.gemini.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

logger = logging.getLogger("marklv.request_handler")

# Mark-LV's built-in inline and discovered action surface. Third-party plugins
# and DIMO's registry stay excluded; the one previously reviewed DIMO bridge is
# included as an ordinary bounded action.
REMOTE_CAPABILITIES = frozenset({
    "system_status", "manage_monitor", "shutdown_jarvis", "save_memory",
    "recall_memory", "undo", "browser_control", "computer_control",
    "computer_settings", "desktop_control", "file_controller", "file_processor",
    "open_app", "send_message", "code_helper", "dev_agent", "game_updater",
    "flight_finder", "reminder", "video_player", "weather_report",
    "web_search", "youtube_video", "dimo_browser_list_tabs", "share_screenshot",
})
REMOTE_CONFIRMATION_EXEMPT = frozenset({
    "system_status", "dimo_browser_list_tabs", "weather_report",
    "web_search", "flight_finder",
})
SHARE_SCREENSHOT_DECLARATION = {
    "name": "share_screenshot",
    "description": (
        "Capture the current desktop and send the image to the authorized "
        "owner's private Telegram chat. Use only when the user explicitly asks "
        "to share or send a screenshot."
    ),
    "parameters": {"type": "OBJECT", "properties": {}},
}
MAX_HISTORY_MESSAGES = 20
MAX_TOOL_ROUNDS = 3


@dataclass(frozen=True)
class RequestContext:
    source: Literal["desktop_text", "desktop_voice", "telegram"]
    conversation_id: str
    response_channel: Literal["desktop", "telegram"]
    user_id: int | None = None
    chat_id: int | None = None
    audio_output: bool = False


@dataclass(frozen=True)
class RequestResult:
    success: bool
    text: str
    engine: str
    model: str
    error_code: str | None = None
    updated_history: list[dict[str, Any]] = field(default_factory=list)


class MarkLVRequestHandler:
    """Run text requests through the active Mark-LV engine and shared tools."""

    def __init__(
        self,
        *,
        engine_provider: Callable[[], str],
        local_model_provider: Callable[[], str],
        local_coordinator_provider: Callable[[], Any],
        local_turn_lock: asyncio.Lock,
        tool_declarations_provider: Callable[[bool], list[dict[str, Any]]],
        tool_executor: Callable[[str, dict[str, Any], RequestContext], str],
        system_prompt_provider: Callable[[bool], str],
        online_generator: Callable[..., tuple[Any, str]] | None = None,
    ):
        self._engine_provider = engine_provider
        self._local_model_provider = local_model_provider
        self._local_coordinator_provider = local_coordinator_provider
        self._local_turn_lock = local_turn_lock
        self._tool_declarations_provider = tool_declarations_provider
        self._tool_executor = tool_executor
        self._system_prompt_provider = system_prompt_provider
        self._online_generator = online_generator
        self._histories: dict[str, list[dict[str, Any]]] = {}
        self._conversation_locks: dict[str, asyncio.Lock] = {}

    def describe_engine(self) -> tuple[str, str]:
        if str(self._engine_provider() or "Gemini Live").lower() == "ollama":
            return "Local Ollama", str(self._local_model_provider() or "Unavailable")
        try:
            from core import gemini
        except ImportError:
            from app.marklv.core import gemini
        return "Gemini Online (Text)", gemini.text_turn_model()

    @staticmethod
    def is_remote(context: RequestContext) -> bool:
        return context.source == "telegram" or context.response_channel == "telegram"

    async def handle(
        self,
        text: str,
        context: RequestContext,
        *,
        initial_history: list[dict[str, Any]] | None = None,
        local_turn_lock_held: bool = False,
        stream_callback: Callable[[str], None] | None = None,
        cancel_event: Any = None,
    ) -> RequestResult:
        clean = str(text or "").strip()
        if not clean:
            return RequestResult(False, "Please send a text request.", "", "", "empty_request")
        remote = self.is_remote(context)
        if remote and (context.response_channel != "telegram" or context.audio_output):
            return RequestResult(False, "Request channel policy rejected the request.", "", "", "channel_policy")

        selected = str(self._engine_provider() or "Gemini Live")
        is_local = selected.lower() == "ollama"
        engine = "Local Ollama" if is_local else "Gemini Online (Text)"
        model = str(self._local_model_provider() or "") if is_local else ""
        tools = self._tool_declarations_provider(remote)
        history = self._histories.setdefault(context.conversation_id, list(initial_history or []))
        conv_lock = self._conversation_locks.setdefault(context.conversation_id, asyncio.Lock())

        async with conv_lock:
            if is_local:
                coordinator = self._local_coordinator_provider()
                if coordinator is None:
                    return RequestResult(False, "Local inference is unavailable.", engine, model, "local_unavailable")
                dispatcher = lambda name, args: self._dispatch(name, args, context, tools)
                async def execute_local_turn():
                    import inspect as _inspect

                    kwargs: dict[str, Any] = {
                        "user_text": clean,
                        "conversation_history": list(history),
                        "tool_declarations": tools,
                        "system_prompt": self._system_prompt_provider(remote),
                        "dispatcher": dispatcher,
                    }
                    try:
                        sig = _inspect.signature(coordinator.execute_turn)
                        has_kw = any(
                            p.kind == _inspect.Parameter.VAR_KEYWORD
                            for p in sig.parameters.values()
                        )
                        if stream_callback is not None and (has_kw or "stream_callback" in sig.parameters):
                            kwargs["stream_callback"] = stream_callback
                        if cancel_event is not None and (has_kw or "cancel_event" in sig.parameters):
                            kwargs["cancel_event"] = cancel_event
                    except (TypeError, ValueError):
                        pass

                    try:
                        return await asyncio.to_thread(
                            coordinator.execute_turn,
                            **kwargs,
                        )
                    except Exception:
                        logger.exception("Local text request failed")
                        return None
                if local_turn_lock_held:
                    turn = await execute_local_turn()
                else:
                    async with self._local_turn_lock:
                        turn = await execute_local_turn()
                if turn is None:
                    return RequestResult(False, "Local inference failed.", engine, model, "local_inference_failed")
                if not turn.is_success:
                    if remote:
                        message = "Local inference failed."
                    else:
                        message = getattr(turn, "error_message", "") or "Local inference failed."
                    return RequestResult(False, message, engine, model, "local_inference_failed")
                history[:] = list((turn.updated_history or [])[-MAX_HISTORY_MESSAGES:])
                return RequestResult(True, str(turn.content or "").strip(), engine, model, updated_history=list(history))

            if self._online_generator is None:
                return RequestResult(False, "Online text inference is unavailable.", engine, "", "online_unavailable")
            try:
                text_out, model = await asyncio.to_thread(
                    self._online_turn, clean, list(history), tools, context
                )
            except Exception:
                logger.exception("Online text request failed")
                return RequestResult(False, "Online inference failed.", engine, model, "online_inference_failed")
            history.extend(({"role": "user", "content": clean}, {"role": "assistant", "content": text_out}))
            history[:] = history[-MAX_HISTORY_MESSAGES:]
            return RequestResult(True, text_out, engine, model, updated_history=list(history))

    def _dispatch(
        self,
        name: str,
        arguments: Any,
        context: RequestContext,
        declarations: list[dict[str, Any]],
    ) -> str:
        if not isinstance(arguments, dict):
            return "Tool arguments must be an object."
        declaration = next((d for d in declarations if d.get("name") == name), None)
        if declaration is None:
            return "This capability is unavailable for this request."
        if self.is_remote(context) and name not in REMOTE_CAPABILITIES:
            return "This capability is unavailable for remote requests."
        try:
            from core.local_turn_coordinator import validate_tool_arguments
        except ImportError:
            from app.marklv.core.local_turn_coordinator import validate_tool_arguments

        valid, _, parsed = validate_tool_arguments(declaration.get("parameters", {}), arguments)
        if not valid:
            return "Tool arguments did not match the declared schema."
        try:
            return str(self._tool_executor(name, parsed, context) or "Done.")
        except Exception:
            logger.exception("Tool execution failed for capability=%s", name)
            return "Tool execution failed."

    def _online_turn(
        self,
        text: str,
        history: list[dict[str, Any]],
        declarations: list[dict[str, Any]],
        context: RequestContext,
    ) -> tuple[str, str]:
        from google.genai import types

        contents = []
        for item in history:
            role = item.get("role")
            body = item.get("content")
            if role in ("user", "assistant", "model") and body:
                contents.append(types.Content(
                    role="user" if role == "user" else "model",
                    parts=[types.Part.from_text(text=str(body))],
                ))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=text)]))

        function_declarations = [
            {
                "name": d["name"],
                "description": d.get("description", ""),
                "parameters": d.get("parameters", {"type": "OBJECT", "properties": {}}),
            }
            for d in declarations
        ]
        system_prompt = self._system_prompt_provider(self.is_remote(context))
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[{"function_declarations": function_declarations}],
        ) if function_declarations else types.GenerateContentConfig(system_instruction=system_prompt)
        final_text = ""
        actual_model = ""

        for _ in range(MAX_TOOL_ROUNDS):
            response, actual_model = self._online_generator(contents, config=config)
            if response is None or not getattr(response, "candidates", None):
                raise RuntimeError("Gemini returned no candidate")
            content = response.candidates[0].content
            calls = []
            if content is not None:
                contents.append(content)
                for part in content.parts or []:
                    function_call = getattr(part, "function_call", None)
                    if function_call:
                        calls.append(function_call)
                    elif getattr(part, "text", None):
                        final_text += part.text
            if not calls:
                if not final_text.strip():
                    raise RuntimeError("Gemini returned an empty text response")
                return final_text.strip(), actual_model

            function_responses = []
            for call in calls:
                name = str(getattr(call, "name", ""))
                args = getattr(call, "args", {})
                result = self._dispatch(name, args, context, declarations)
                function_responses.append(types.Part.from_function_response(
                    name=name,
                    response={"result": result},
                ))
            contents.append(types.Content(role="user", parts=function_responses))

        raise RuntimeError("Gemini tool round limit reached")


def remote_tool_declarations(declarations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return only Mark-LV built-ins reviewed for the owner-only remote channel."""
    filtered = [
        dict(declaration)
        for declaration in declarations
        if isinstance(declaration, dict)
        and declaration.get("name") in REMOTE_CAPABILITIES
        and isinstance(declaration.get("parameters"), dict)
    ]
    if not any(item.get("name") == "share_screenshot" for item in filtered):
        filtered.append(dict(SHARE_SCREENSHOT_DECLARATION))
    return filtered


def remote_confirmation_required(name: str) -> bool:
    """Require owner approval except for the explicitly low-risk read-only set."""
    return str(name or "") not in REMOTE_CONFIRMATION_EXEMPT
