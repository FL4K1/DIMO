"""Deterministic tests for the thin Telegram transport and shared request path."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app.marklv.core.request_handler import (
    MarkLVRequestHandler,
    REMOTE_CAPABILITIES,
    RequestContext,
    remote_confirmation_required,
    remote_tool_declarations,
)
from app.marklv.core.telegram_adapter import TelegramAdapter, TelegramSettings


def _decl(name="system_status", schema=None):
    return {
        "name": name,
        "description": name,
        "parameters": schema or {"type": "OBJECT", "properties": {}},
    }


class FakeUpdater:
    def __init__(self):
        self.running = False
        self.calls = []

    async def start_polling(self, **kwargs):
        self.calls.append(kwargs)
        self.running = True

    async def stop(self):
        self.running = False


class FakeBot:
    def __init__(self):
        self.messages = []
        self.photos = []
        self.sent_event = asyncio.Event()

    async def send_message(self, **kwargs):
        self.messages.append(kwargs)
        self.sent_event.set()
        return SimpleNamespace(message_id=len(self.messages))

    async def send_photo(self, **kwargs):
        self.photos.append(kwargs)
        return SimpleNamespace(message_id=len(self.photos))


class FakeApplication:
    def __init__(self):
        self.updater = FakeUpdater()
        self.bot = FakeBot()
        self.running = False
        self.events = []
        self.handlers = []
        self.error_handler = None

    def add_handler(self, handler):
        self.handlers.append(handler)

    def add_error_handler(self, handler):
        self.error_handler = handler

    async def initialize(self):
        self.events.append("initialize")

    async def start(self):
        self.events.append("start")
        self.running = True

    async def stop(self):
        self.events.append("stop")
        self.running = False

    async def shutdown(self):
        self.events.append("shutdown")


class FakeMessage:
    def __init__(self, text="hello"):
        self.text = text
        self.sent = []
        self.edits = []

    async def reply_text(self, text):
        self.sent.append(text)
        return FakeAcknowledgement(self)


class FakeAcknowledgement:
    def __init__(self, message):
        self.message = message

    async def edit_text(self, text):
        self.message.edits.append(text)


class FakeCallbackQuery:
    def __init__(self, data):
        self.data = data
        self.answers = []
        self.edits = []

    async def answer(self, text=None, show_alert=False):
        self.answers.append((text, show_alert))

    async def edit_message_text(self, text):
        self.edits.append(text)


def _update(user_id=42, chat_type="private", chat_id=42, text="hello"):
    return SimpleNamespace(
        effective_user=SimpleNamespace(id=user_id),
        effective_chat=SimpleNamespace(id=chat_id, type=chat_type),
        effective_message=FakeMessage(text),
    )


class TelegramAdapterTests(unittest.IsolatedAsyncioTestCase):
    def test_settings_fail_closed_and_parse_one_numeric_owner(self):
        from unittest.mock import patch

        with patch.dict("os.environ", {
            "TELEGRAM_ENABLED": "true",
            "TELEGRAM_BOT_TOKEN": "token",
            "TELEGRAM_ALLOWED_USER_ID": "not-an-id",
        }, clear=True):
            config = TelegramSettings.from_environment()
        self.assertTrue(config.enabled)
        self.assertEqual(config.bot_token, "token")
        self.assertIsNone(config.owner_user_id)

    async def test_disabled_mode_does_not_build_or_start_client(self):
        factory = Mock()
        adapter = TelegramAdapter(
            TelegramSettings(False, "token", 42), Mock(),
            status_provider=lambda: {}, application_factory=factory,
        )
        self.assertFalse(await adapter.start())
        factory.assert_not_called()
        self.assertEqual(adapter.status, "DISABLED")

    async def test_enabled_lifecycle_uses_single_polling_worker_and_stops_cleanly(self):
        app = FakeApplication()
        adapter = TelegramAdapter(
            TelegramSettings(True, "token", 42), Mock(),
            status_provider=lambda: {}, application_factory=lambda token: app,
        )
        self.assertTrue(await adapter.start())
        self.assertEqual(app.events, ["initialize", "start"])
        self.assertEqual(adapter.status, "CONNECTED")
        self.assertEqual(len(app.updater.calls), 1)
        self.assertEqual(app.updater.calls[0]["allowed_updates"], ["message", "callback_query"])
        self.assertFalse(app.updater.calls[0]["drop_pending_updates"])
        self.assertEqual(app.updater.calls[0]["bootstrap_retries"], -1)
        await adapter.stop()
        self.assertEqual(app.events, ["initialize", "start", "stop", "shutdown"])
        self.assertEqual(adapter.status, "DISCONNECTED")

    async def test_missing_credentials_fail_closed(self):
        adapter = TelegramAdapter(
            TelegramSettings(True, "", 42), Mock(), status_provider=lambda: {},
            application_factory=Mock(),
        )
        self.assertFalse(await adapter.start())
        self.assertEqual(adapter.status, "ERROR")

    async def test_startup_failure_reports_stable_code_without_exception_text(self):
        class InvalidToken(Exception):
            pass

        class FailingApplication(FakeApplication):
            async def initialize(self):
                raise InvalidToken("secret-looking token value")

        app = FailingApplication()
        statuses = []
        adapter = TelegramAdapter(
            TelegramSettings(True, "token", 42), Mock(), status_provider=lambda: {},
            status_callback=statuses.append,
            application_factory=lambda token: app,
        )
        self.assertFalse(await adapter.start())
        self.assertEqual(adapter.status, "ERROR")
        self.assertEqual(adapter.last_error_code, "invalid_token")
        self.assertEqual(statuses[-1], "ERROR (invalid_token)")
        self.assertNotIn("secret-looking", " ".join(statuses))

    async def test_remote_confirmation_executes_only_after_owner_approves(self):
        adapter = TelegramAdapter(TelegramSettings(True, "token", 42), Mock(), status_provider=lambda: {})
        adapter._application = SimpleNamespace(bot=FakeBot())
        adapter._loop = asyncio.get_running_loop()
        operation = Mock(return_value="restart scheduled")
        work = asyncio.create_task(asyncio.to_thread(
            adapter.confirm_and_execute, 42, 42, "computer_settings: restart", operation,
            timeout=2.0,
        ))
        await adapter._application.bot.sent_event.wait()
        operation.assert_not_called()
        prompt = adapter._application.bot.messages[0]
        token = prompt["reply_markup"].inline_keyboard[0][0].callback_data.split(":", 2)[2]
        query = FakeCallbackQuery(f"tc:y:{token}")
        update = SimpleNamespace(
            callback_query=query,
            effective_user=SimpleNamespace(id=42),
            effective_chat=SimpleNamespace(id=42, type="private"),
        )
        await adapter._confirmation_callback(update, None)
        self.assertEqual(await work, "restart scheduled")
        operation.assert_called_once_with()
        self.assertEqual(query.edits, ["Approved. JARVIS is carrying out the action."])

    async def test_screenshot_is_sent_only_to_the_authenticated_owner_chat(self):
        adapter = TelegramAdapter(TelegramSettings(True, "token", 42), Mock(), status_provider=lambda: {})
        adapter._application = SimpleNamespace(bot=FakeBot())
        adapter._loop = asyncio.get_running_loop()
        self.assertTrue(await asyncio.to_thread(
            adapter.send_photo_sync, 42, 42, b"image-bytes", caption="desktop screenshot",
        ))
        self.assertEqual(adapter._application.bot.photos[0]["chat_id"], 42)
        self.assertEqual(adapter._application.bot.photos[0]["caption"], "desktop screenshot")
        self.assertFalse(await asyncio.to_thread(
            adapter.send_photo_sync, 99, 42, b"image-bytes", caption="should be blocked",
        ))
        self.assertEqual(len(adapter._application.bot.photos), 1)

    async def test_remote_confirmation_cannot_be_approved_from_another_user(self):
        adapter = TelegramAdapter(TelegramSettings(True, "token", 42), Mock(), status_provider=lambda: {})
        adapter._application = SimpleNamespace(bot=FakeBot())
        adapter._loop = asyncio.get_running_loop()
        operation = Mock(return_value="should not execute")
        work = asyncio.create_task(asyncio.to_thread(
            adapter.confirm_and_execute, 42, 42, "shutdown", operation,
            timeout=2.0,
        ))
        await adapter._application.bot.sent_event.wait()
        prompt = adapter._application.bot.messages[0]
        token = prompt["reply_markup"].inline_keyboard[0][0].callback_data.split(":", 2)[2]
        query = FakeCallbackQuery(f"tc:y:{token}")
        update = SimpleNamespace(
            callback_query=query,
            effective_user=SimpleNamespace(id=99),
            effective_chat=SimpleNamespace(id=42, type="private"),
        )
        await adapter._confirmation_callback(update, None)
        self.assertEqual(await work, "The action was not approved; nothing was done.")
        operation.assert_not_called()

    def test_sdk_application_build_registers_only_text_and_owner_commands(self):
        adapter = TelegramAdapter(
            TelegramSettings(True, "123456:local-test-token", 42), Mock(), status_provider=lambda: {},
        )
        app = adapter._build_application()
        self.assertEqual(set(app.handlers), {0})
        self.assertEqual(len(app.handlers[0]), 5)
        self.assertIsNotNone(app.error_handlers)

    async def test_owner_only_private_chat_authentication(self):
        adapter = TelegramAdapter(
            TelegramSettings(True, "token", 42), Mock(), status_provider=lambda: {},
        )
        self.assertTrue(await adapter._authorized(_update()))
        self.assertFalse(await adapter._authorized(_update(user_id=43)))
        self.assertFalse(await adapter._authorized(_update(chat_type="group")))
        self.assertFalse(await adapter._authorized(SimpleNamespace(effective_user=None, effective_chat=None)))

    async def test_message_handler_sends_text_context_only(self):
        handler = Mock()

        async def handle(text, context):
            self.assertEqual(text, "hello")
            self.assertEqual(context.source, "telegram")
            self.assertEqual(context.response_channel, "telegram")
            self.assertFalse(context.audio_output)
            return SimpleNamespace(success=True, engine="Local Ollama", model="qwen2.5:7b", text="answer")

        handler.handle = handle
        adapter = TelegramAdapter(TelegramSettings(True, "token", 42), handler, status_provider=lambda: {})
        update = _update()
        await adapter._text_message(update, None)
        self.assertEqual(len(update.effective_message.edits), 1)
        self.assertEqual(update.effective_message.edits[0], "answer")
        self.assertNotIn("Engine:", update.effective_message.edits[0])
        handler.describe_engine.assert_not_called()

    async def test_message_handler_turns_unexpected_failure_into_safe_reply(self):
        handler = Mock()
        handler.handle = Mock(side_effect=RuntimeError("secret token and traceback detail"))
        adapter = TelegramAdapter(TelegramSettings(True, "token", 42), handler, status_provider=lambda: {})
        update = _update()

        await adapter._text_message(update, None)

        self.assertEqual(update.effective_message.sent, ["Thinking…"])
        self.assertEqual(update.effective_message.edits, ["I couldn't complete that request. Please try again."])
        self.assertNotIn("secret token", " ".join(update.effective_message.edits))

    async def test_successful_empty_model_reply_gets_safe_fallback(self):
        handler = Mock()

        async def handle(text, context):
            return SimpleNamespace(success=True, engine="Gemini Online (Text)", model="gemini", text="  ")

        handler.handle = handle
        adapter = TelegramAdapter(TelegramSettings(True, "token", 42), handler, status_provider=lambda: {})
        update = _update()

        await adapter._text_message(update, None)

        self.assertEqual(update.effective_message.edits, ["I couldn't complete that request. Please try again."])


class RequestHandlerTests(unittest.IsolatedAsyncioTestCase):
    def _handler(self, *, engine="Gemini Live", coordinator=None, declarations=None, executor=None, online=None):
        return MarkLVRequestHandler(
            engine_provider=lambda: engine,
            local_model_provider=lambda: "qwen2.5:7b",
            local_coordinator_provider=lambda: coordinator,
            local_turn_lock=asyncio.Lock(),
            tool_declarations_provider=lambda remote: declarations or [],
            tool_executor=executor or (lambda name, args, context: "ok"),
            system_prompt_provider=lambda remote: "text-only prompt",
            online_generator=online,
        )

    def test_remote_allowlist_contains_only_reviewed_capabilities(self):
        self.assertIn("system_status", REMOTE_CAPABILITIES)
        self.assertIn("dimo_browser_list_tabs", REMOTE_CAPABILITIES)
        self.assertIn("computer_settings", REMOTE_CAPABILITIES)
        self.assertIn("open_app", REMOTE_CAPABILITIES)
        self.assertIn("computer_control", REMOTE_CAPABILITIES)
        self.assertIn("browser_control", REMOTE_CAPABILITIES)
        self.assertIn("file_controller", REMOTE_CAPABILITIES)
        self.assertIn("send_message", REMOTE_CAPABILITIES)
        self.assertIn("share_screenshot", REMOTE_CAPABILITIES)
        self.assertNotIn("send_telegram_message", REMOTE_CAPABILITIES)
        declarations = remote_tool_declarations([
            _decl("system_status"), _decl("dimo_browser_list_tabs"), _decl("shutdown_jarvis"),
            {"name": "bad_schema", "parameters": "all"},
        ])
        self.assertEqual({item["name"] for item in declarations}, {
            "system_status", "dimo_browser_list_tabs", "shutdown_jarvis", "share_screenshot",
        })

    def test_remote_mutations_and_private_memory_require_owner_confirmation(self):
        self.assertFalse(remote_confirmation_required("system_status"))
        self.assertFalse(remote_confirmation_required("dimo_browser_list_tabs"))
        self.assertTrue(remote_confirmation_required("recall_memory"))
        self.assertTrue(remote_confirmation_required("open_app"))
        self.assertTrue(remote_confirmation_required("share_screenshot"))

    def test_telegram_approval_bypasses_hud_gate_once_without_os_action(self):
        try:
            from core import confirm
        except ImportError:
            from app.marklv.core import confirm
        called = []
        with confirm.remote_approval("restart"):
            result = confirm.request("restart", "Restart", "Confirm restart", lambda: called.append(True) or "restart queued")
        self.assertEqual(result, "restart queued")
        self.assertEqual(called, [True])

    async def test_remote_tool_dispatch_rejects_unknown_and_invalid_args_before_execution(self):
        executor = Mock(return_value="ok")
        schema = {"type": "OBJECT", "properties": {"count": {"type": "INTEGER"}}}
        handler = self._handler(declarations=[_decl(schema=schema)], executor=executor)
        context = RequestContext("telegram", "chat", "telegram")
        self.assertEqual(handler._dispatch("shutdown_jarvis", {}, context, [_decl(schema=schema)]),
                         "This capability is unavailable for this request.")
        self.assertEqual(handler._dispatch("system_status", {"count": "wrong"}, context, [_decl(schema=schema)]),
                         "Tool arguments did not match the declared schema.")
        self.assertEqual(handler._dispatch("system_status", {"extra": 1}, context, [_decl(schema=schema)]),
                         "Tool arguments did not match the declared schema.")
        executor.assert_not_called()

    async def test_online_text_turn_uses_injected_central_text_helper_and_returns_model(self):
        response = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[
            SimpleNamespace(function_call=None, text="hello from text model")
        ]))])
        generator = Mock(return_value=(response, "gemini-3.5-flash"))
        handler = self._handler(online=generator)
        context = RequestContext("telegram", "chat", "telegram")
        result = await handler.handle("hello", context)
        self.assertTrue(result.success)
        self.assertEqual(result.text, "hello from text model")
        self.assertEqual(result.model, "gemini-3.5-flash")
        generator.assert_called_once()

    async def test_remote_online_tool_call_dispatches_only_allowlisted_empty_schema(self):
        call = SimpleNamespace(name="system_status", args={})
        tool_response = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[
            SimpleNamespace(function_call=call, text=None)
        ]))])
        final_response = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[
            SimpleNamespace(function_call=None, text="status received")
        ]))])
        generator = Mock(side_effect=[(tool_response, "gemini-3.5-flash"), (final_response, "gemini-3.5-flash")])
        executor = Mock(return_value="CPU normal")
        handler = self._handler(declarations=[_decl()], online=generator, executor=executor)
        result = await handler.handle("status", RequestContext("telegram", "chat", "telegram"))
        self.assertTrue(result.success)
        self.assertEqual(result.text, "status received")
        executor.assert_called_once_with("system_status", {}, unittest.mock.ANY)

    async def test_local_request_reuses_initialized_coordinator_without_audio(self):
        coordinator = Mock()
        coordinator.execute_turn.return_value = SimpleNamespace(
            is_success=True, content="local answer", updated_history=[{"role": "assistant", "content": "local answer"}],
        )
        handler = self._handler(engine="Ollama", coordinator=coordinator)
        context = RequestContext("telegram", "chat", "telegram", audio_output=False)
        result = await handler.handle("hello", context)
        self.assertTrue(result.success)
        self.assertEqual(result.text, "local answer")
        coordinator.execute_turn.assert_called_once()
        self.assertEqual(coordinator.execute_turn.call_args.kwargs["tool_declarations"], [])


if __name__ == "__main__":
    unittest.main()
