from celery import shared_task
from django.utils.timezone import now
import os, sys


BUGHOUND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'BugHound'))


@shared_task(bind=True, queue="bughound")
def bughound_fetch(self):
    from django_app.apps.bughound.models import BughoundLog
    log_entry = BughoundLog.objects.create(
        status="running", log_output="Starting BugHound fetch...\n",
        celery_task_id=self.request.id or "",
    )
    try:
        from django_app.apps.controlpanel.models import GlobalSetting
        parent = os.path.dirname(BUGHOUND_ROOT)
        if parent not in sys.path:
            sys.path.insert(0, parent)
        if BUGHOUND_ROOT not in sys.path:
            sys.path.insert(0, BUGHOUND_ROOT)

        os.environ["MODE"] = "api"
        os.environ["NOTIFY"] = GlobalSetting.get("bh_notify") or "False"
        os.environ["DISCORD_WEBHOOK"] = GlobalSetting.get("bughound_discord_webhook_url") or ""
        os.environ["TELEGRAM_TOKEN"] = GlobalSetting.get("bh_telegram_token") or ""
        os.environ["TELEGRAM_CHAT_ID"] = GlobalSetting.get("bh_telegram_chat_id") or ""
        os.environ["WATCH_HACKERONE"] = GlobalSetting.get("bh_watch_h1") or "True"
        os.environ["WATCH_BUGCROWD"] = GlobalSetting.get("bh_watch_bc") or "True"
        os.environ["WATCH_INTIGRITI"] = GlobalSetting.get("bh_watch_it") or "False"
        os.environ["WATCH_YESWEHACK"] = GlobalSetting.get("bh_watch_ywh") or "False"
        os.environ["WATCH_VDP"] = GlobalSetting.get("bh_watch_vdp") or "True"
        os.environ["HACKERONE_USERNAME"] = GlobalSetting.get("bh_h1_username") or ""
        os.environ["HACKERONE_TOKEN"] = GlobalSetting.get("bh_h1_token") or ""
        os.environ["INTIGRITI_TOKEN"] = GlobalSetting.get("bh_intigriti_token") or ""
        os.environ["DB_NAME"] = "bbpanel-watch"
        os.environ["DB_HOST"] = "watch-mongo"
        os.environ["DB_PORT"] = "27017"

        from mongoengine import connect, disconnect
        try:
            disconnect(alias="default")
        except Exception:
            pass
        connect(db="bbpanel-watch", host="watch-mongo", port=27017, alias="default")
        from mongoengine.connection import get_db
        db = get_db()

        for k in list(sys.modules.keys()):
            if k.startswith("BugHound") or k.startswith("config"):
                del sys.modules[k]

        log_entry.refresh_from_db()
        if log_entry.status == "stopped":
            return

        from BugHound.fetch_programs.api import get_programs_api
        log_entry.log_output += "[3/3] Fetching programs...\n"
        log_entry.save()

        summary = get_programs_api() or {}

        log_entry.refresh_from_db()
        if log_entry.status == "stopped":
            return

        log_entry.log_output += "Fetch completed.\n"
        for coll, label in [("hackerone_program","HackerOne"),("bugcrowd_program","Bugcrowd"),("intigriti_program","Intigriti"),("yeswehack_program","YesWeHack")]:
            c = db[coll].count_documents({}) if coll in db.list_collection_names() else 0
            log_entry.log_output += f"  {label}: {c} programs\n"

        # Report anything that went wrong so the reason is visible in the job log
        for error in summary.get("errors", []):
            log_entry.log_output += f"  ERROR: {error}\n"
        skipped = summary.get("skipped", [])
        if skipped:
            log_entry.log_output += f"  Skipped {len(skipped)} program(s):\n"
            for entry in skipped:
                log_entry.log_output += f"    - {entry.get('platform')}:{entry.get('handle')} ({entry.get('reason')})\n"
        log_entry.save()
        log_entry.status = "success"
    except Exception as e:
        import traceback
        log_entry.log_output += f"Error: {e}\n{traceback.format_exc()}\n"
        log_entry.status = "failed"
        log_entry.save()
        return

    final_status = log_entry.status
    log_entry.refresh_from_db()
    if log_entry.status == "stopped":
        final_status = "stopped"
    log_entry.status = final_status
    if final_status not in ("failed", "stopped"):
        log_entry.finished_at = now()
    log_entry.save()
