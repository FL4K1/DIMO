"""Thin Telegram transport for Mark-LV's shared text request handler."""

from __future__ import annotations

import asyncio
import logging
import os
import secrets
import threading
from io import BytesIO
from dataclasses import dataclass
from typing import Any, Callable

logger = logging.getLogger("marklv.telegram_adapter")


@dataclass
class _PendingConfirmation:
    user_id: int
    chat_id: int
    event: threading.Event
    approved: bool = False


@dataclass(frozen=True)
class TelegramSettings:
    enabled: bool
    bot_token: str
    owner_user_id: int | None

    @classmethod
    def from_environment(cls) -> "TelegramSettings":
        raw_owner = os.environ.get("TELEGRAM_ALLOWED_USER_ID", "").strip()
        try:
            owner = int(raw_owner) if raw_owner else None
        except ValueError:
            owner = None
        return cls(
            enabled=os.environ.get("TELEGRAM_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"},
            bot_token=os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(),
            owner_user_id=owner if owner and owner > 0 else None,
        )


class TelegramAdapter:
    """Own Telegram polling and response delivery, never inference or tools."""

    def __init__(
        self,
        settings: TelegramSettings,
        request_handler: Any,
        *,
        status_provider: Callable[[], dict[str, str]],
        status_callback: Callable[[str], None] | None = None,
        application_factory: Callable[[str], Any] | None = None,
    ):
        self.settings = settings
        self.request_handler = request_handler
        self._status_provider = status_provider
        self._status_callback = status_callback
        self._application_factory = application_factory
        self._application = None
        self._status = "DISABLED"
        self._started = False
        self._stopping = False
        self.last_error_code: str | None = None
        self._loop = None
        self._pending_confirmations: dict[str, _PendingConfirmation] = {}
        self._confirmation_lock = threading.Lock()

    @property
    def status(self) -> str:
        return self._status

    def _set_status(self, status: str, *, detail: str | None = None) -> None:
        self._status = status
        if self._status_callback:
            try:
                self._status_callback(f"{status} ({detail})" if detail else status)
            except Exception:
                logger.warning("Telegram status callback failed")

    async def start(self) -> bool:
        if not self.settings.enabled:
            self._set_status("DISABLED")
            return False
        if self._started:
            return True
        if not self.settings.bot_token or self.settings.owner_user_id is None:
            self.last_error_code = "configuration_missing"
            self._set_status("ERROR", detail=self.last_error_code)
            logger.error("Telegram configuration invalid: token or owner ID missing")
            return False

        self.last_error_code = None
        self._loop = asyncio.get_running_loop()
        self._set_status("CONNECTING")
        try:
            app = self._application_factory(self.settings.bot_token) if self._application_factory else self._build_application()
            self._application = app
            await app.initialize()
            await app.start()
            await app.updater.start_polling(
                drop_pending_updates=False,
                allowed_updates=["message", "callback_query"],
                bootstrap_retries=-1,
            )
            self._started = True
            self._stopping = False
            self._set_status("CONNECTED")
            return True
        except Exception as exc:
            self.last_error_code = self._startup_error_code(exc)
            self._set_status("ERROR", detail=self.last_error_code)
            logger.error("Telegram startup failed (code=%s)", self.last_error_code)
            await self._shutdown_application()
            return False

    @staticmethod
    def _startup_error_code(exc: Exception) -> str:
        error_type = type(exc).__name__
        if error_type == "InvalidToken":
            return "invalid_token"
        if error_type == "ModuleNotFoundError" and getattr(exc, "name", "") == "telegram":
            return "sdk_missing"
        if error_type in {"TimedOut", "ConnectTimeout", "ReadTimeout", "TimeoutError"}:
            return "network_timeout"
        if error_type in {"NetworkError", "ConnectError", "OSError"}:
            return "network_error"
        return "startup_error"

    async def stop(self) -> None:
        self._stopping = True
        self._set_status("DISCONNECTED" if self.settings.enabled else "DISABLED")
        with self._confirmation_lock:
            pending, self._pending_confirmations = self._pending_confirmations, {}
        for item in pending.values():
            item.approved = False
            item.event.set()
        await self._shutdown_application()
        self._stopping = False

    async def _shutdown_application(self) -> None:
        app, self._application = self._application, None
        self._started = False
        if app is None:
            return
        try:
            updater = getattr(app, "updater", None)
            if updater is not None and getattr(updater, "running", False):
                await updater.stop()
        except Exception as exc:
            logger.warning("Telegram poller shutdown issue (%s)", type(exc).__name__)
        try:
            if getattr(app, "running", False):
                await app.stop()
        except Exception as exc:
            logger.warning("Telegram application shutdown issue (%s)", type(exc).__name__)
        try:
            await app.shutdown()
        except Exception as exc:
            logger.warning("Telegram resource cleanup issue (%s)", type(exc).__name__)

    def _build_application(self):
        from telegram.ext import (
            ApplicationBuilder, CallbackQueryHandler, CommandHandler,
            MessageHandler, filters,
        )

        app = ApplicationBuilder().token(self.settings.bot_token).concurrent_updates(4).build()
        app.add_handler(CommandHandler("start", self._start_command))
        app.add_handler(CommandHandler("help", self._help_command))
        app.add_handler(CommandHandler("status", self._status_command))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._text_message))
        app.add_handler(CallbackQueryHandler(self._confirmation_callback, pattern=r"^tc:"))
        app.add_error_handler(self._handle_error)
        return app

    def confirm_and_execute(
        self,
        user_id: int,
        chat_id: int,
        description: str,
        execute: Callable[[], str],
        *,
        timeout: float = 90.0,
    ) -> str:
        """Ask the authenticated owner in Telegram, then run a parked action.

        Called from the request worker thread; the event loop stays free to
        process the inline-button callback while this worker waits.
        """
        try:
            if asyncio.get_running_loop() is self._loop:
                return "Telegram confirmation cannot block its event loop; no action was taken."
        except RuntimeError:
            pass
        if (
            user_id != self.settings.owner_user_id
            or chat_id != user_id
            or not self._application
            or self._loop is None
        ):
            return "Telegram confirmation is unavailable; no action was taken."
        token = secrets.token_urlsafe(9)
        pending = _PendingConfirmation(user_id, chat_id, threading.Event())
        with self._confirmation_lock:
            if any(item.chat_id == chat_id for item in self._pending_confirmations.values()):
                return "Another Telegram confirmation is already pending; no action was taken."
            self._pending_confirmations[token] = pending

        try:
            from telegram import InlineKeyboardButton, InlineKeyboardMarkup

            markup = InlineKeyboardMarkup([[
                InlineKeyboardButton("Approve", callback_data=f"tc:y:{token}"),
                InlineKeyboardButton("Cancel", callback_data=f"tc:n:{token}"),
            ]])
            prompt = f"Approve this JARVIS action?\n{description[:2500]}\nExpires in {int(timeout)} seconds."
            future = asyncio.run_coroutine_threadsafe(
                self._application.bot.send_message(chat_id=chat_id, text=prompt, reply_markup=markup),
                self._loop,
            )
            future.result(timeout=15)
            pending.event.wait(timeout=max(1.0, timeout))
            if not pending.approved:
                return "The action was not approved; nothing was done."
            try:
                return str(execute() or "Done.")
            except Exception as exc:
                logger.error("Approved Telegram action failed (%s)", type(exc).__name__)
                return "The approved action failed."
        except Exception as exc:
            logger.error("Telegram confirmation transport failed (%s)", type(exc).__name__)
            return "Telegram confirmation failed; no action was taken."
        finally:
            with self._confirmation_lock:
                self._pending_confirmations.pop(token, None)

    def send_photo_sync(
        self,
        user_id: int | None,
        chat_id: int | None,
        image_bytes: bytes,
        *,
        caption: str,
        filename: str = "screenshot.jpg",
    ) -> bool:
        """Send a captured image only to the already-authorized private owner."""
        if (
            user_id != self.settings.owner_user_id
            or chat_id is None
            or chat_id != user_id
            or not image_bytes
            or self._application is None
            or self._loop is None
        ):
            return False
        try:
            photo = BytesIO(image_bytes)
            photo.name = filename if filename in {"screenshot.jpg", "screenshot.png"} else "screenshot.jpg"
            future = asyncio.run_coroutine_threadsafe(
                self._application.bot.send_photo(
                    chat_id=chat_id,
                    photo=photo,
                    caption=caption[:900],
                ),
                self._loop,
            )
            future.result(timeout=20)
            return True
        except Exception as exc:
            logger.error("Telegram screenshot send failed (%s)", type(exc).__name__)
            return False

    async def _confirmation_callback(self, update: Any, context: Any) -> None:
        query = getattr(update, "callback_query", None)
        if query is None or not await self._authorized(update):
            return
        data = str(getattr(query, "data", ""))
        parts = data.split(":", 2)
        if len(parts) != 3 or parts[0] != "tc" or parts[1] not in {"y", "n"}:
            return
        with self._confirmation_lock:
            pending = self._pending_confirmations.pop(parts[2], None)
        if pending is None or pending.user_id != update.effective_user.id or pending.chat_id != update.effective_chat.id:
            await query.answer("This confirmation expired or is invalid.", show_alert=True)
            return
        pending.approved = parts[1] == "y"
        pending.event.set()
        await query.answer("Approved." if pending.approved else "Cancelled.")
        try:
            await query.edit_message_text(
                "Approved. JARVIS is carrying out the action." if pending.approved
                else "Cancelled. Nothing was done."
            )
        except Exception:
            pass

    async def _authorized(self, update: Any) -> bool:
        user = getattr(update, "effective_user", None)
        chat = getattr(update, "effective_chat", None)
        if user is None or chat is None:
            return False
        return chat.type == "private" and user.id == self.settings.owner_user_id

    async def _start_command(self, update: Any, context: Any) -> None:
        if not await self._authorized(update):
            return
        await update.effective_message.reply_text(
            "JARVIS is ready for private text requests while the PC application is running. "
            "Use /help to see the available commands and read-only capabilities."
        )

    async def _help_command(self, update: Any, context: Any) -> None:
        if not await self._authorized(update):
            return
        await update.effective_message.reply_text(
            "Commands: /start, /help, /status\n"
            "Mark-LV actions are available in this private chat. Actions that change settings, "
            "apps, files, messages or power require an inline approval before they run.\n"
            "Screenshots are sent only to this authorized private chat."
        )

    async def _status_command(self, update: Any, context: Any) -> None:
        if not await self._authorized(update):
            return
        state = self._status_provider()
        lines = [
            "JARVIS STATUS",
            f"Host: {state.get('host', 'Running')}",
            f"Telegram: {self._status}",
            f"Engine: {state.get('engine', 'Unavailable')}",
            f"Model: {state.get('model', 'Unavailable')}",
        ]
        if state.get("ollama"):
            lines.append(f"Ollama: {state['ollama']}")
        lines.append("Current task: Sequential request handling")
        await update.effective_message.reply_text("\n".join(lines))

    async def _text_message(self, update: Any, context: Any) -> None:
        if not await self._authorized(update):
            return
        message = update.effective_message
        text = str(getattr(message, "text", "") or "").strip()
        if not text:
            return

        try:
            from core.request_handler import RequestContext
        except ImportError:
            from app.marklv.core.request_handler import RequestContext

        request_context = RequestContext(
            source="telegram",
            conversation_id=f"telegram:{update.effective_user.id}:{update.effective_chat.id}",
            response_channel="telegram",
            user_id=update.effective_user.id,
            chat_id=update.effective_chat.id,
            audio_output=False,
        )
        acknowledgement = await message.reply_text("Thinking…")
        try:
            result = await self.request_handler.handle(text, request_context)
        except Exception as exc:
            logger.error("Telegram request failed (%s)", type(exc).__name__)
            result = None
        if result is None:
            reply = "I couldn't complete that request. Please try again."
        elif result.success:
            reply = str(result.text or "").strip()
            if not reply:
                reply = "I couldn't complete that request. Please try again."
        else:
            reply = str(result.text or f"I couldn't complete that request ({result.error_code or 'request_failed'}).")
        chunks = [reply[i:i + 3800] for i in range(0, max(len(reply), 1), 3800)]
        try:
            await acknowledgement.edit_text(chunks[0])
        except Exception:
            await message.reply_text(chunks[0])
        for chunk in chunks[1:]:
            await message.reply_text(chunk)

    async def _handle_error(self, update: Any, context: Any) -> None:
        error = getattr(context, "error", None)
        if error is not None and type(error).__name__ in {"NetworkError", "TimedOut"}:
            if not self._stopping:
                self._set_status("RECONNECTING")
        logger.error("Telegram update failed (%s)", type(error).__name__ if error else "unknown")

