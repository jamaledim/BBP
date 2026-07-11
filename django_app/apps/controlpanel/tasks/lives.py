from django_app.core.settings import PROJECT_ROOT
from django_app.apps.controlpanel.tasks.notification import _set_current_step, run_and_log

from celery import shared_task

watch_path = PROJECT_ROOT / "bbpanel_watch"

@shared_task
def scan_lives(scope, resolvers, threads, scan_id=None):
    _set_current_step(scan_id, "Running DNS resolution")
    resolvers = ",".join(resolvers) if resolvers else ''
    threads = threads or '100'
    result = run_and_log(scan_id, f"python3 {watch_path}/ns/watch_ns.py -d {scope} -r {resolvers} -t {threads}")
    if result is False:
        return {"status": "failed", "scope": scope, "error": f"Live scan failed for {scope}"}