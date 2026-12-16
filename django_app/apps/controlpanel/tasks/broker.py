from celery import chain

from django.core.exceptions import ValidationError

from django_app.apps.controlpanel.tasks.subdomains import passive_scan, active_scan
from django_app.apps.controlpanel.tasks.lives import scan_lives
from django_app.apps.controlpanel.tasks.http import scan_http_services

from bbpanel_watch.database.selectors import (
    get_program_by_id
)

from django_app.apps.controlpanel.tasks.notification import on_job_finish, on_task_error

from celery import shared_task
import json
from django_app.apps.controlpanel.models import ScanJob
from django.utils.timezone import make_aware
from datetime import datetime


@shared_task
def queue_periodic_scan(program_id, scan_types):
    from django_app.apps.controlpanel.models import GlobalSetting
    max_active = int(GlobalSetting.get("max_active_jobs", 1))
    active_running = ScanJob.objects.filter(status="running").count()
    active_program = ScanJob.objects.filter(program_id=program_id, status="running").count()

    for scan_type in scan_types:
        job = ScanJob.objects.create(
            program_id=program_id,
            scheduled_time=make_aware(datetime.now()),
            scan_type=scan_type,
            triggered_by="auto"
        )
        if active_program > 0 or active_running >= max_active:
            pass
        else:
            try:
                queue_job(job=job, run_at=0)
                active_running += 1
            except ValidationError:
                job.status = "failed"
                job.log_output = f"Job creation failed for scantype {scan_type}"
                job.save()


def queue_job(job:object=None,scopes:list=None, run_at:object=None):
    if not job:
        raise ValidationError("job is required")
    
    program = get_program_by_id(program_id=job.program_id)
    
    if not program:
        raise ValidationError("program not found")
    
    program_obj = program.json()
    
    scopes = scopes or program_obj["scopes"]
    program_config = program_obj.get("config")
    type = job.scan_type

    error_cb = on_task_error.s(str(job.scan_id))
    
    workflow = None
    subdomain_cfg = program_config.get("subdomain") or {}
    for scope in scopes:
        for mode in subdomain_cfg.get("modes", []):
            if mode not in ("passive", "active", "full"):
                raise ValidationError(f"Invalid mode '{mode}'. Must be 'passive', 'active', or 'full'.")            
            if type == "subdomain":
                
                # passive subdomain scan
                if mode in ['passive', 'full']:
                    step = passive_scan.si(
                        providers=subdomain_cfg.get("passive_providers", []),
                        scope=scope,
                        scan_id=job.scan_id
                        ).set(link_error=error_cb)            
                    workflow = step if workflow is None else workflow | step
                # active subdomain scan
                if mode in ['active', 'full']:
                    active_types = subdomain_cfg.get("active_types")
                    if 'static' in active_types and 'dynamic' in active_types:
                        active_type='both'
                    else:
                        active_type = active_types[0]     

                    step = active_scan.si(
                        active_type=active_type,
                        scope=scope,
                        resolvers=subdomain_cfg.get("active_resolvers", ""),
                        scan_id=job.scan_id
                    ).set(link_error=error_cb)             
                workflow = step if workflow is None else workflow | step
                
        # live scan
        if type == "lives":
            lives_params = program_config.get("lives") or {}
            step = scan_lives.si(
                scope=scope,
                resolvers=lives_params.get("live_resolvers") or [],
                threads=lives_params.get("live_threads") or 100,
                scan_id=job.scan_id
            ).set(link_error=error_cb)
            workflow = step if workflow is None else workflow | step
            
        # http scan
        if type == "http":
            http_params = program_config.get("http") or {}
            step = scan_http_services.si(
                scope=scope,
                threads=http_params.get("http_threads") or 10,
                ports=http_params.get("http_ports") or [],
                headers=http_params.get("http_headers") or [],
                scan_id=job.scan_id
            ).set(link_error=error_cb)
            workflow = step if workflow is None else workflow | step
    
    if not workflow:
        raise ValidationError(f"An error accured in job creation process for scantype {type}")
    
    final_workflow = chain(workflow, on_job_finish.s(str(job.scan_id)))
    
    if run_at:
        final_workflow.apply_async(eta=run_at)
    else:
        final_workflow.apply_async()