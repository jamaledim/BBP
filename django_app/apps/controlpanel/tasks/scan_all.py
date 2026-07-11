from celery import shared_task
from django_app.core.settings import PROJECT_ROOT
from django_app.apps.controlpanel.tasks.notification import run_and_log

watch_path = PROJECT_ROOT / "bbpanel_watch"


@shared_task
def scan_all_subdomains():
    return run_and_log(None, f"python3 {watch_path}/enum/watch_enum_all.py")


@shared_task
def scan_all_lives():
    return run_and_log(None, f"python3 {watch_path}/ns/watch_ns_all.py")


@shared_task
def scan_all_http():
    return run_and_log(None, f"python3 {watch_path}/http/watch_http_all.py")
