import logging
from discord_webhook import DiscordWebhook

logger = logging.getLogger(__name__)


def _get_webhook_url(key="scan_discord_webhook_url"):
    try:
        from django_app.apps.controlpanel.models import GlobalSetting
        return GlobalSetting.get(key) or ""
    except Exception:
        return ""


def _notifications_enabled():
    try:
        from django_app.apps.controlpanel.models import GlobalSetting
        val = GlobalSetting.get("discord_notifications")
        return val != "false"
    except Exception:
        return True


def send_to_discord(message: str, key: str = "scan_discord_webhook_url"):
    if not _notifications_enabled():
        return
    try:
        webhook_url = _get_webhook_url(key)
        if not webhook_url:
            return
        webhook = DiscordWebhook(url=webhook_url, content=message)
        webhook.execute()
    except Exception as e:
        logger.error("Error sending Discord message: %s", e)
