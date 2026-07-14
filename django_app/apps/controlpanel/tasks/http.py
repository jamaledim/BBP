from django_app.core.settings import PROJECT_ROOT
from django_app.apps.controlpanel.tasks.notification import _set_current_step, run_and_log

from celery import shared_task

watch_path = PROJECT_ROOT / "bbpanel_watch"


@shared_task
def scan_http_services(scope:str, threads:str, ports:list, headers:list, scan_id=None) -> None:
    _set_current_step(scan_id, "Running HTTP service probe")

    ports = ",".join(str(p) for p in (ports or []))
    command = f"python3 {watch_path}/http/watch_http.py -d {scope} -t {threads} -p {ports}"
    
    for header in headers:
        for k,v in header.items():
            command += f" -H {k}:{v}"
    
    result = run_and_log(scan_id, command, timeout=28800)
    if result is False:
        return {"status": "failed", "scope": scope, "error": f"HTTP scan failed for {scope}"}
