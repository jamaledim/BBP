from bbpanel_watch.utils import run_command_in_bash
from django_app.core.settings import PROJECT_ROOT

watch_path = PROJECT_ROOT / "bbpanel_watch"

def run_nuclei(scope):
    run_command_in_bash(f"python3 {watch_path._str}/nuclei/watch_nuclei.py {scope}")