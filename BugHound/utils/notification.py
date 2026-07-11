from config import config
from logs import setup_logger
from .telegram import send_telegram_message
from .discord import send_discord_message

logger = setup_logger('Notification', 'logs/notifservice.log')


def _save_to_db(data):
    try:
        import django, os
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
        django.setup()
        from django_app.apps.bughound.models import BughoundChange
        for change in data.get("changes", []):
            BughoundChange.objects.create(
                platform=data.get("program_platform", "").lower(),
                program_name=data.get("program_name", ""),
                change_type=change.get("status", "unknown"),
                details={
                    "asset_identifier": change.get("asset_identifier"),
                    "asset_type": change.get("asset_type"),
                    "asset_bounty": change.get("asset_bounty"),
                    "old_value": change.get("old_value") or change.get("old_type") or change.get("old_state"),
                    "new_value": change.get("new_value") or change.get("new_type") or change.get("new_state"),
                    "field_name": change.get("field_name"),
                    "list_of_assets": change.get("list_of_assets"),
                }
            )
    except Exception as e:
        logger.error(f"Failed to save change to DB: {e}")


def send_notification(data):
    _save_to_db(data)

    notif_config = config()
    if notif_config.get("NOTIFY", "").lower() not in ["true", "1", "t"]:
        return

    if notif_config.get("TELEGRAM_CHAT_ID") and notif_config.get("TELEGRAM_TOKEN"):
        try:
            send_telegram_message(data)
        except Exception as e:
            logger.error(f"Unexpected Error {e}")
    if notif_config.get("DISCORD_WEBHOOK"):
        try:
            send_discord_message(data)
        except Exception as e:
            logger.error(f"Unexpected Error {e}")
