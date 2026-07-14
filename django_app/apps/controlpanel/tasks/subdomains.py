import os

from django.core.exceptions import ValidationError

from django_app.apps.controlpanel.tasks.config import config
from django_app.apps.controlpanel.tasks.notification import _set_current_step, run_and_log
from bbpanel_watch.utils import run_command_in_bash
from django_app.core.settings import PROJECT_ROOT

from celery import (
    shared_task,
    chain
)

watch_path = PROJECT_ROOT / "bbpanel_watch"

VALID_PROVIDERS = config().get("subdomain_enumeration").get("passive").get("providers")

@shared_task
def scan_subdomains(scope:str, mode:str = 'passive', providers:list = None, active_type:str = 'static') -> None:
    """
        usage: Pass domain and enumeration mode:
            - passive -> requires providers
            - active -> requires active_type
    """

    if mode not in ("passive", "active", "full"):
        raise ValidationError(f"Invalid mode '{mode}'. Must be 'passive', 'active', or 'full'.")
    
    workflow = None
    
    if mode =="passive":
        step = passive_scan.si(providers, scope)
        workflow = step if workflow is None else workflow | step
            
    elif mode == 'active':
        step = active_scan.si(active_type, scope)
        workflow = step if workflow is None else workflow | step
            
    elif mode == 'full':
        workflow = chain(
            passive_scan.si(providers, scope),
            active_scan.si(active_type)
        )

    return workflow
    
@shared_task
def passive_scan(providers, scope, scan_id=None):
    if not providers or not scope:
        raise ValidationError(f"Error accured: providers: {providers}, scope: {scope}")
    failed = 0
    cfg = config()
    chaos_token = cfg.get("subdomain_enumeration", {}).get("passive", {}).get("tokens", {}).get("chaos", "")
    for provider in providers:
        if provider not in VALID_PROVIDERS:
            raise ValidationError(f"Invalid provider '{provider}'. Must be: {', '.join(VALID_PROVIDERS)}")
        _set_current_step(scan_id, f"Running {provider}")
        if provider == "chaos":
            os.environ["CHAOS_TOKEN"] = chaos_token or ""
        if provider == "subfinder":
            from django_app.apps.controlpanel.models import GlobalSetting
            subfinder_config = GlobalSetting.get("subfinder_provider_config") or ""
            os.environ["SUBFINDER_PROVIDER_CONFIG"] = subfinder_config
        result = run_and_log(scan_id, f"python {str(watch_path)}/enum/watch_{provider}.py {scope}")
        if result is False:
            failed += 1
    if failed == len(providers):
        return {"status": "failed", "scope": scope, "error": f"All {failed} providers failed for {scope}"}

@shared_task
def active_scan(active_type, scope, resolvers:list=None, scan_id=None):
    resolvers = ",".join(resolvers) if resolvers else ''
    if active_type not in ("static", "dynamic", "both"):
        raise ValidationError("When mode is 'active', active_type must be 'static', 'dynamic', or 'both'.")
    if active_type == 'static':
        _set_current_step(scan_id, "Running static brute-force")
        result = run_and_log(scan_id, f"python {str(watch_path)}/ns/watch_ns_static_brute.py -d {scope} -r '{resolvers}'")
    elif active_type == 'dynamic':
        _set_current_step(scan_id, "Running dynamic brute-force")
        result = run_and_log(scan_id, f"python {str(watch_path)}/ns/watch_ns_dynamic_brute.py -d {scope} -r '{resolvers}'")
    else:
        _set_current_step(scan_id, "Running static brute-force")
        r1 = run_and_log(scan_id, f"python {str(watch_path)}/ns/watch_ns_static_brute.py -d {scope} -r '{resolvers}'")
        _set_current_step(scan_id, "Running dynamic brute-force")
        r2 = run_and_log(scan_id, f"python {str(watch_path)}/ns/watch_ns_dynamic_brute.py -d {scope} -r '{resolvers}'")
        result = r1 or r2
    if result is False:
        return {"status": "failed", "scope": scope, "error": f"Active scan failed for {scope}"}