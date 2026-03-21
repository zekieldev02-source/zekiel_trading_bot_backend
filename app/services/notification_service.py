import logging
from dataclasses import dataclass, field

import httpx

from app.core.config import settings

_TELEGRAM_API_BASE = "https://api.telegram.org"
_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NotificationPayload:
    """Message payload to send to a Telegram user.

    Serves as the single contract between callers and the notification system.
    The `dispatch` implementation can be swapped (queue, Redis, Celery) without changing call sites.
    """

    telegram_id: int
    text: str
    parse_mode: str = field(default="Markdown")
    reply_markup: dict | None = field(default=None)


async def dispatch(payload: NotificationPayload) -> bool:
    """Async entry point — for call sites in coroutines."""
    return await _send_message(payload)


def dispatch_sync(payload: NotificationPayload) -> bool:
    """Sync entry point — for non-async FastAPI services.

    Can be swapped with a queued implementation (Redis, asyncio.Queue, Celery) without
    changing call sites.
    """
    return _send_message_sync(payload)


def _build_body(payload: NotificationPayload) -> dict:
    body: dict = {
        "chat_id": payload.telegram_id,
        "text": payload.text,
        "parse_mode": payload.parse_mode,
    }
    if payload.reply_markup is not None:
        body["reply_markup"] = payload.reply_markup
    return body


async def _send_message(payload: NotificationPayload) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN:
        return False

    url = f"{_TELEGRAM_API_BASE}/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=_build_body(payload))
            resp.raise_for_status()
            return True
    except httpx.HTTPStatusError as exc:
        _logger.warning(
            "Telegram API error for chat_id=%s: HTTP %s — %s",
            payload.telegram_id,
            exc.response.status_code,
            exc.response.text[:120],
        )
        return False
    except httpx.RequestError as exc:
        _logger.warning(
            "Telegram request failed for chat_id=%s: %s",
            payload.telegram_id,
            exc,
        )
        return False


def _send_message_sync(payload: NotificationPayload) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN:
        return False

    url = f"{_TELEGRAM_API_BASE}/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url, json=_build_body(payload))
            resp.raise_for_status()
            return True
    except httpx.HTTPStatusError as exc:
        _logger.warning(
            "Telegram API error for chat_id=%s: HTTP %s — %s",
            payload.telegram_id,
            exc.response.status_code,
            exc.response.text[:120],
        )
        return False
    except httpx.RequestError as exc:
        _logger.warning(
            "Telegram request failed for chat_id=%s: %s",
            payload.telegram_id,
            exc,
        )
        return False
