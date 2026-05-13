from __future__ import annotations

import logging

from .config import NotificationConfig
from .http import post_json

LOGGER = logging.getLogger(__name__)


def notify(config: NotificationConfig, message: str) -> None:
    if not config.enabled:
        return
    _telegram(config.telegram, message)
    _webhook("Discord", config.discord, message, key="content")
    _webhook("Slack", config.slack, message, key="text")


def _telegram(config: dict, message: str) -> None:
    if not config.get("enabled"):
        return
    token = config.get("bot_token")
    chat_id = config.get("chat_id")
    if not token or not chat_id:
        LOGGER.warning("Telegram activado sin bot_token/chat_id")
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        result = post_json(url, {"chat_id": chat_id, "text": message}, timeout=10)
        if isinstance(result, dict) and result.get("ok") is False:
            LOGGER.error("Telegram rechazo la notificacion: %s", result)
            return
        LOGGER.info("Notificacion enviada por Telegram")
    except Exception:
        LOGGER.exception("No se pudo enviar notificacion por Telegram")


def _webhook(name: str, config: dict, message: str, key: str) -> None:
    if not config.get("enabled"):
        return
    url = config.get("webhook_url")
    if not url:
        LOGGER.warning("%s activado sin webhook_url", name)
        return
    try:
        post_json(url, {key: message}, timeout=10)
        LOGGER.info("Notificacion enviada por %s", name)
    except Exception:
        LOGGER.exception("No se pudo enviar notificacion por %s", name)
