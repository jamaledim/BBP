from discord_webhook import DiscordWebhook


def _get_webhook_url():
    try:
        from django_app.apps.controlpanel.models import GlobalSetting
        return GlobalSetting.get("scan_discord_webhook_url") or ""
    except Exception:
        return ""


def _notifications_enabled():
    try:
        from django_app.apps.controlpanel.models import GlobalSetting
        val = GlobalSetting.get("discord_notifications")
        return val != "false"
    except Exception:
        return True


def send_to_discord(message: str, webhook_url: str = None):
    if not _notifications_enabled():
        return
    try:
        webhook_url = webhook_url or _get_webhook_url()
        if not webhook_url:
            return
        webhook = DiscordWebhook(url=webhook_url, content=message)
        webhook.execute()
    except Exception as e:
        print(f"Error sending Discord message: {e}")
